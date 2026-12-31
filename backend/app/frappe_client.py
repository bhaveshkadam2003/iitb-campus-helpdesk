"""Async HTTP client for Frappe Helpdesk REST API with history consistency."""

from __future__ import annotations

import json
import logging
from typing import Any
from urllib.parse import quote

import httpx

from .config import Settings
from .workflow import (
    STATUS_OPEN,
    build_history_comment_content,
    parse_history_comment,
    strip_html,
    utc_now_iso,
)

logger = logging.getLogger(__name__)

TICKET_SUMMARY_FIELDS = [
    "name",
    "subject",
    "ticket_type",
    "status",
    "raised_by",
    "creation",
    "modified",
]

TICKET_DETAIL_FIELDS = TICKET_SUMMARY_FIELDS + [
    "description",
    "resolution_details",
]


class FrappeError(RuntimeError):
    """Base error for Frappe API failures."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class FrappeNotFoundError(FrappeError):
    def __init__(self, ticket_id: str):
        super().__init__(f"Ticket '{ticket_id}' was not found in Frappe.", status_code=404)


class FrappeConsistencyError(FrappeError):
    """Raised when a history write fails and status rollback was attempted."""

    def __init__(self, message: str, *, rolled_back: bool):
        super().__init__(message, status_code=502 if rolled_back else 500)
        self.rolled_back = rolled_back


def _extract_frappe_error(response: httpx.Response) -> str:
    """Turn Frappe's JSON error body into a readable single-line message."""
    try:
        data = response.json()
    except ValueError:
        text = response.text.strip()
        return f"HTTP {response.status_code}: {text[:240]}" if text else f"HTTP {response.status_code}"

    # Frappe often nests user-facing messages in `_server_messages`.
    raw_messages = data.get("_server_messages")
    if raw_messages:
        try:
            outer = json.loads(raw_messages) if isinstance(raw_messages, str) else raw_messages
            parsed_msgs: list[str] = []
            for item in outer:
                inner = json.loads(item) if isinstance(item, str) else item
                msg = inner.get("message") if isinstance(inner, dict) else str(inner)
                if msg:
                    parsed_msgs.append(strip_html(str(msg)))
            if parsed_msgs:
                return "; ".join(parsed_msgs)
        except (ValueError, TypeError):
            pass

    if data.get("exception"):
        return strip_html(str(data["exception"]))
    if data.get("message"):
        return strip_html(str(data["message"]))
    return f"HTTP {response.status_code} from Frappe"


def _map_ticket_summary(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(doc.get("name", "")),
        "title": str(doc.get("subject", "")),
        "category": str(doc.get("ticket_type") or "Other"),
        "status": str(doc.get("status") or STATUS_OPEN),
        "requester_email": str(doc.get("raised_by") or ""),
        "created_at": str(doc.get("creation") or ""),
        "updated_at": str(doc.get("modified") or doc.get("creation") or ""),
    }


class FrappeClient:
    """Thin client wrapping only the Frappe Helpdesk operations this API needs."""

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self._transport = transport

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"token {self.settings.frappe_api_key}:{self.settings.frappe_api_secret}",
        }
        if self.settings.frappe_site_host:
            headers["Host"] = self.settings.frappe_site_host
        return headers

    def _require_configured(self) -> None:
        if not self.settings.is_frappe_configured:
            raise FrappeError(
                "Frappe API credentials are not configured. Copy .env.example to .env "
                "and set FRAPPE_URL, FRAPPE_API_KEY, and FRAPPE_API_SECRET.",
                status_code=503,
            )

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_configured()
        url = f"{self.settings.frappe_url}{path}"
        try:
            async with httpx.AsyncClient(
                timeout=self.settings.frappe_timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.request(
                    method,
                    url,
                    headers=self._headers(),
                    params=params,
                    json=json_body,
                )
        except httpx.RequestError as exc:
            raise FrappeError(
                f"Unable to reach Frappe Helpdesk at {self.settings.frappe_url}: {exc}",
                status_code=503,
            ) from exc

        if response.status_code == 404:
            raise FrappeError("Resource not found in Frappe.", status_code=404)
        if response.status_code >= 400:
            raise FrappeError(_extract_frappe_error(response), status_code=502)

        try:
            return response.json()
        except ValueError as exc:
            raise FrappeError("Frappe returned a non-JSON response.", status_code=502) from exc

    async def check_connection(self) -> tuple[bool, str]:
        if not self.settings.is_frappe_configured:
            return False, "Missing FRAPPE_API_KEY / FRAPPE_API_SECRET in .env"
        try:
            payload = await self._request("GET", "/api/method/frappe.auth.get_logged_user")
            user = payload.get("message", "unknown")
            return True, f"Connected as {user}"
        except FrappeError as exc:
            return False, exc.message

    async def list_tickets(
        self,
        *,
        status: str | None = None,
        category: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        filters: list[list[str]] = []
        if status:
            filters.append(["status", "=", status])
        if category:
            filters.append(["ticket_type", "=", category])

        params: dict[str, Any] = {
            "fields": json.dumps(TICKET_SUMMARY_FIELDS),
            "order_by": "creation desc",
            "limit_page_length": str(limit),
        }
        if filters:
            params["filters"] = json.dumps(filters)

        payload = await self._request("GET", "/api/resource/HD%20Ticket", params=params)
        rows = payload.get("data", [])
        return [_map_ticket_summary(row) for row in rows]

    async def get_ticket_raw(self, ticket_id: str) -> dict[str, Any]:
        encoded_id = quote(ticket_id, safe="")
        try:
            payload = await self._request("GET", f"/api/resource/HD%20Ticket/{encoded_id}")
        except FrappeError as exc:
            if exc.status_code == 404:
                raise FrappeNotFoundError(ticket_id) from exc
            raise
        data = payload.get("data")
        if not isinstance(data, dict):
            raise FrappeNotFoundError(ticket_id)
        return data

    async def list_history(self, ticket_id: str) -> list[dict[str, Any]]:
        filters = [
            ["reference_doctype", "=", "HD Ticket"],
            ["reference_name", "=", ticket_id],
            ["comment_type", "=", "Comment"],
        ]
        params = {
            "fields": json.dumps(["name", "content", "creation"]),
            "filters": json.dumps(filters),
            "order_by": "creation asc",
            "limit_page_length": "200",
        }
        payload = await self._request("GET", "/api/resource/Comment", params=params)
        entries: list[dict[str, Any]] = []
        for comment in payload.get("data", []):
            parsed = parse_history_comment(comment)
            if parsed is not None:
                entries.append(parsed)
        return entries

    async def _create_history_comment(
        self,
        *,
        ticket_id: str,
        from_status: str | None,
        to_status: str,
        resolution_note: str | None = None,
    ) -> dict[str, Any]:
        timestamp = utc_now_iso()
        content = build_history_comment_content(
            from_status=from_status,
            to_status=to_status,
            timestamp=timestamp,
            resolution_note=resolution_note,
        )
        payload = await self._request(
            "POST",
            "/api/resource/Comment",
            json_body={
                "comment_type": "Comment",
                "reference_doctype": "HD Ticket",
                "reference_name": ticket_id,
                "content": content,
            },
        )
        comment_doc = payload.get("data", {})
        return {
            "id": comment_doc.get("name"),
            "from_status": from_status,
            "to_status": to_status,
            "timestamp": timestamp,
            "resolution_note": resolution_note,
        }

    async def get_ticket_detail(self, ticket_id: str) -> dict[str, Any]:
        doc = await self.get_ticket_raw(ticket_id)
        history = await self.list_history(ticket_id)
        summary = _map_ticket_summary(doc)
        resolution_text = strip_html(doc.get("resolution_details"))
        return {
            **summary,
            "description": strip_html(doc.get("description")),
            "resolution_note": resolution_text or None,
            "history": history,
        }

    async def create_ticket(
        self,
        *,
        title: str,
        description: str,
        category: str,
        requester_email: str,
    ) -> dict[str, Any]:
        """Create an Open HD Ticket and its initial history entry atomically (with rollback)."""
        create_payload = await self._request(
            "POST",
            "/api/resource/HD%20Ticket",
            json_body={
                "subject": title,
                "description": description,
                "ticket_type": category,
                "raised_by": requester_email,
                "status": STATUS_OPEN,
            },
        )
        doc = create_payload.get("data") or {}
        ticket_id = str(doc.get("name", ""))
        if not ticket_id:
            raise FrappeError("Frappe did not return a ticket ID after creation.", status_code=502)

        try:
            history_entry = await self._create_history_comment(
                ticket_id=ticket_id,
                from_status=None,
                to_status=STATUS_OPEN,
                resolution_note=None,
            )
        except FrappeError as history_exc:
            logger.warning(
                "Initial history write failed for %s (%s); attempting compensating delete.",
                ticket_id,
                history_exc.message,
            )
            encoded_id = quote(ticket_id, safe="")
            try:
                await self._request("DELETE", f"/api/resource/HD%20Ticket/{encoded_id}")
                rolled_back = True
            except FrappeError as rollback_exc:
                logger.error(
                    "Compensating delete failed for %s: %s", ticket_id, rollback_exc.message
                )
                rolled_back = False

            if rolled_back:
                raise FrappeConsistencyError(
                    "Failed to record initial ticket history; the newly created ticket was rolled back.",
                    rolled_back=True,
                ) from history_exc
            raise FrappeConsistencyError(
                f"Failed to record initial history AND failed to roll back ticket '{ticket_id}'. "
                "Manual reconciliation is required in Frappe.",
                rolled_back=False,
            ) from history_exc

        summary = _map_ticket_summary(doc)
        return {
            **summary,
            "description": strip_html(doc.get("description") or description),
            "resolution_note": None,
            "history": [history_entry],
        }

    async def apply_status_change(
        self,
        *,
        ticket_id: str,
        previous_status: str,
        previous_resolution_details: str | None,
        target_status: str,
        resolution_note: str | None,
    ) -> dict[str, Any]:
        """Update ticket status and persist history comment; roll back status if history fails."""
        encoded_id = quote(ticket_id, safe="")
        update_body: dict[str, Any] = {"status": target_status}
        if resolution_note is not None:
            update_body["resolution_details"] = resolution_note

        update_payload = await self._request(
            "PUT",
            f"/api/resource/HD%20Ticket/{encoded_id}",
            json_body=update_body,
        )
        updated_doc = update_payload.get("data") or {}

        try:
            await self._create_history_comment(
                ticket_id=ticket_id,
                from_status=previous_status,
                to_status=target_status,
                resolution_note=resolution_note,
            )
        except FrappeError as history_exc:
            logger.warning(
                "History write failed for %s (%s); rolling back status to %s.",
                ticket_id,
                history_exc.message,
                previous_status,
            )
            rollback_body: dict[str, Any] = {"status": previous_status}
            if resolution_note is not None:
                rollback_body["resolution_details"] = previous_resolution_details or ""
            try:
                await self._request(
                    "PUT",
                    f"/api/resource/HD%20Ticket/{encoded_id}",
                    json_body=rollback_body,
                )
                rolled_back = True
            except FrappeError as rollback_exc:
                logger.error(
                    "Status rollback FAILED for %s: %s", ticket_id, rollback_exc.message
                )
                rolled_back = False

            if rolled_back:
                raise FrappeConsistencyError(
                    f"Failed to save history entry; ticket '{ticket_id}' was rolled back "
                    f"to '{previous_status}' to keep status and history consistent.",
                    rolled_back=True,
                ) from history_exc
            raise FrappeConsistencyError(
                f"Failed to save history entry AND failed to roll back ticket '{ticket_id}' "
                f"to '{previous_status}'. Manual reconciliation is required in Frappe.",
                rolled_back=False,
            ) from history_exc

        # Return fresh view including full persisted history.
        history = await self.list_history(ticket_id)
        summary = _map_ticket_summary(updated_doc)
        resolution_text = strip_html(updated_doc.get("resolution_details"))
        return {
            **summary,
            "description": strip_html(updated_doc.get("description")),
            "resolution_note": resolution_text or None,
            "history": history,
        }
