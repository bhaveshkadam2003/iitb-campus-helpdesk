"""Domain constants, transition rules, and history serialization helpers."""

from __future__ import annotations

import html
import json
import re
from datetime import datetime, timezone
from typing import Any

# Canonical campus categories mapped directly to Frappe's `HD Ticket Type` (`ticket_type`).
CAMPUS_CATEGORIES: tuple[str, ...] = (
    "Software Installation",
    "Account & Access",
    "Network & VPN",
    "Academic Portal",
    "Bug Report",
    "Other",
)

# Canonical workflow statuses backed by Frappe's `HD Ticket Status`.
STATUS_OPEN = "Open"
STATUS_IN_PROGRESS = "In Progress"
STATUS_RESOLVED = "Resolved"

WORKFLOW_STATUSES: tuple[str, ...] = (
    STATUS_OPEN,
    STATUS_IN_PROGRESS,
    STATUS_RESOLVED,
)

# Strictly enforced state machine: Open -> In Progress -> Resolved
ALLOWED_TRANSITIONS: dict[str, tuple[str, ...]] = {
    STATUS_OPEN: (STATUS_IN_PROGRESS,),
    STATUS_IN_PROGRESS: (STATUS_RESOLVED,),
    STATUS_RESOLVED: (),
}

# Prefix used inside Frappe `Comment.content` so structured application history
# entries are unambiguously identifiable and still readable inside Frappe Desk.
HISTORY_PREFIX = "[CAMPUS_HELPDESK_HISTORY]"

_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\n{3,}")


class WorkflowValidationError(ValueError):
    """Raised when a ticket status transition or resolution note is invalid."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def strip_html(value: str | None) -> str:
    """Convert Frappe HTML Text Editor output into clean readable text."""
    if not value:
        return ""
    text = value.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
    text = text.replace("</p>", "\n").replace("</div>", "\n")
    text = _TAG_RE.sub("", text)
    text = html.unescape(text)
    text = _WHITESPACE_RE.sub("\n\n", text)
    return text.strip()


def validate_transition(
    current_status: str,
    target_status: str,
    resolution_note: str | None,
) -> str | None:
    """Validate status transition and resolution note rules.

    Returns the trimmed resolution note (or None when not resolving).
    Raises WorkflowValidationError on any invalid input.
    """
    if target_status not in WORKFLOW_STATUSES:
        allowed_list = ", ".join(WORKFLOW_STATUSES)
        raise WorkflowValidationError(
            f"Unsupported status '{target_status}'. Allowed statuses: {allowed_list}."
        )

    if current_status == target_status:
        raise WorkflowValidationError(
            f"Ticket is already in status '{current_status}'."
        )

    allowed_next = ALLOWED_TRANSITIONS.get(current_status, ())
    if target_status not in allowed_next:
        if not allowed_next:
            raise WorkflowValidationError(
                f"Invalid transition: '{current_status}' -> '{target_status}'. "
                f"Resolved tickets cannot transition to another status."
            )
        expected = ", ".join(allowed_next)
        raise WorkflowValidationError(
            f"Invalid transition: '{current_status}' -> '{target_status}'. "
            f"From '{current_status}', only '{expected}' is allowed."
        )

    cleaned_note = (resolution_note or "").strip()
    if target_status == STATUS_RESOLVED:
        if not cleaned_note:
            raise WorkflowValidationError(
                "A non-blank resolution note is required before resolving a ticket."
            )
        return cleaned_note

    return cleaned_note or None


def build_history_comment_content(
    *,
    from_status: str | None,
    to_status: str,
    timestamp: str,
    resolution_note: str | None = None,
) -> str:
    """Encode a status transition event as a Frappe Comment payload."""
    payload = {
        "from_status": from_status,
        "to_status": to_status,
        "timestamp": timestamp,
        "resolution_note": resolution_note,
    }
    return f"{HISTORY_PREFIX} {json.dumps(payload, ensure_ascii=False)}"


def parse_history_comment(comment_doc: dict[str, Any]) -> dict[str, Any] | None:
    """Extract a structured history entry from a Frappe Comment doc, if matching."""
    raw_content = strip_html(comment_doc.get("content", ""))
    if not raw_content.startswith(HISTORY_PREFIX):
        return None

    json_part = raw_content[len(HISTORY_PREFIX) :].strip()
    try:
        parsed = json.loads(json_part)
    except json.JSONDecodeError:
        return None

    if not isinstance(parsed, dict) or not parsed.get("to_status"):
        return None

    return {
        "id": comment_doc.get("name"),
        "from_status": parsed.get("from_status"),
        "to_status": parsed.get("to_status"),
        "timestamp": parsed.get("timestamp") or comment_doc.get("creation"),
        "resolution_note": parsed.get("resolution_note") or None,
    }
