"""Pydantic request and response schemas for the Campus Helpdesk API."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .workflow import CAMPUS_CATEGORIES, WORKFLOW_STATUSES


class TicketCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(..., min_length=3, max_length=140, description="Short issue summary")
    description: str = Field(..., min_length=5, max_length=4000, description="Detailed problem description")
    category: str = Field(..., description="Maps to Frappe HD Ticket Type")
    requester_email: EmailStr = Field(..., description="Student or staff email address")

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Title cannot be blank.")
        return value.strip()

    @field_validator("description")
    @classmethod
    def description_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Description cannot be blank.")
        return value.strip()

    @field_validator("category")
    @classmethod
    def category_allowed(cls, value: str) -> str:
        if value not in CAMPUS_CATEGORIES:
            allowed = ", ".join(CAMPUS_CATEGORIES)
            raise ValueError(f"Unsupported category '{value}'. Allowed: {allowed}.")
        return value


class StatusUpdateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    status: str = Field(..., description="Target status: Open, In Progress, or Resolved")
    resolution_note: str | None = Field(
        default=None,
        max_length=2000,
        description="Required non-blank note when transitioning to Resolved",
    )

    @field_validator("status")
    @classmethod
    def status_known(cls, value: str) -> str:
        if value not in WORKFLOW_STATUSES:
            allowed = ", ".join(WORKFLOW_STATUSES)
            raise ValueError(f"Unsupported status '{value}'. Allowed: {allowed}.")
        return value


class HistoryEntry(BaseModel):
    id: str | None = None
    from_status: str | None = None
    to_status: str
    timestamp: str
    resolution_note: str | None = None


class TicketSummary(BaseModel):
    id: str
    title: str
    category: str
    status: str
    requester_email: str
    created_at: str
    updated_at: str


class TicketDetail(TicketSummary):
    description: str
    resolution_note: str | None = None
    allowed_next_statuses: list[str]
    history: list[HistoryEntry]


class MetaResponse(BaseModel):
    categories: list[str]
    statuses: list[str]
    allowed_transitions: dict[str, list[str]]


class HealthResponse(BaseModel):
    status: str
    python_api: str
    frappe_connected: bool
    frappe_url: str
    frappe_message: str
