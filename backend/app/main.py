"""FastAPI application for the IIT Bombay ASC Campus Helpdesk."""

from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import Settings, get_settings
from .frappe_client import FrappeClient, FrappeError
from .schemas import (
    HealthResponse,
    MetaResponse,
    StatusUpdateRequest,
    TicketCreateRequest,
    TicketDetail,
    TicketSummary,
)
from .workflow import (
    ALLOWED_TRANSITIONS,
    CAMPUS_CATEGORIES,
    WORKFLOW_STATUSES,
    WorkflowValidationError,
    validate_transition,
)

settings = get_settings()

app = FastAPI(
    title="Campus Helpdesk Python API",
    description="Focused API gateway between the React UI and Frappe Helpdesk.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
)


def get_frappe_client() -> FrappeClient:
    return FrappeClient(get_settings())


def _enrich_detail(ticket: dict) -> dict:
    current_status = ticket.get("status", "")
    return {
        **ticket,
        "allowed_next_statuses": list(ALLOWED_TRANSITIONS.get(current_status, ())),
    }


@app.exception_handler(FrappeError)
async def frappe_error_handler(_request, exc: FrappeError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.get("/api/health", response_model=HealthResponse, tags=["system"])
async def health(client: FrappeClient = Depends(get_frappe_client)) -> HealthResponse:
    connected, message = await client.check_connection()
    return HealthResponse(
        status="ok" if connected else "degraded",
        python_api="ok",
        frappe_connected=connected,
        frappe_url=client.settings.frappe_url,
        frappe_message=message,
    )


@app.get("/api/meta", response_model=MetaResponse, tags=["system"])
async def meta() -> MetaResponse:
    return MetaResponse(
        categories=list(CAMPUS_CATEGORIES),
        statuses=list(WORKFLOW_STATUSES),
        allowed_transitions={k: list(v) for k, v in ALLOWED_TRANSITIONS.items()},
    )


@app.get("/api/tickets", response_model=list[TicketSummary], tags=["tickets"])
async def list_tickets(
    status: str | None = Query(default=None, description="Filter by ticket status"),
    category: str | None = Query(default=None, description="Filter by campus category (HD Ticket Type)"),
    client: FrappeClient = Depends(get_frappe_client),
) -> list[TicketSummary]:
    if status and status not in WORKFLOW_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported status filter '{status}'. Allowed: {', '.join(WORKFLOW_STATUSES)}.",
        )
    if category and category not in CAMPUS_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported category filter '{category}'. Allowed: {', '.join(CAMPUS_CATEGORIES)}.",
        )
    rows = await client.list_tickets(status=status, category=category)
    return [TicketSummary(**row) for row in rows]


@app.post("/api/tickets", response_model=TicketDetail, status_code=201, tags=["tickets"])
async def create_ticket(
    payload: TicketCreateRequest,
    client: FrappeClient = Depends(get_frappe_client),
) -> TicketDetail:
    created = await client.create_ticket(
        title=payload.title,
        description=payload.description,
        category=payload.category,
        requester_email=str(payload.requester_email),
    )
    return TicketDetail(**_enrich_detail(created))


@app.get("/api/tickets/{ticket_id}", response_model=TicketDetail, tags=["tickets"])
async def get_ticket(
    ticket_id: str,
    client: FrappeClient = Depends(get_frappe_client),
) -> TicketDetail:
    detail = await client.get_ticket_detail(ticket_id)
    return TicketDetail(**_enrich_detail(detail))


@app.patch("/api/tickets/{ticket_id}/status", response_model=TicketDetail, tags=["tickets"])
async def update_ticket_status(
    ticket_id: str,
    payload: StatusUpdateRequest,
    client: FrappeClient = Depends(get_frappe_client),
) -> TicketDetail:
    # Always read the authoritative current state from Frappe first.
    current_doc = await client.get_ticket_raw(ticket_id)
    current_status = str(current_doc.get("status") or "")
    previous_resolution_details = current_doc.get("resolution_details")

    try:
        cleaned_note = validate_transition(
            current_status=current_status,
            target_status=payload.status,
            resolution_note=payload.resolution_note,
        )
    except WorkflowValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    updated = await client.apply_status_change(
        ticket_id=ticket_id,
        previous_status=current_status,
        previous_resolution_details=previous_resolution_details,
        target_status=payload.status,
        resolution_note=cleaned_note,
    )
    return TicketDetail(**_enrich_detail(updated))
