"""Unit tests for workflow validation and compensating rollback consistency."""

from __future__ import annotations

import asyncio
import json
import sys
import unittest
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import Settings
from app.frappe_client import FrappeClient, FrappeConsistencyError
from app.workflow import (
    STATUS_IN_PROGRESS,
    STATUS_OPEN,
    STATUS_RESOLVED,
    WorkflowValidationError,
    build_history_comment_content,
    parse_history_comment,
    strip_html,
    validate_transition,
)


class WorkflowValidationTests(unittest.TestCase):
    def test_valid_open_to_in_progress(self) -> None:
        note = validate_transition(STATUS_OPEN, STATUS_IN_PROGRESS, None)
        self.assertIsNone(note)

    def test_valid_in_progress_to_resolved_with_note(self) -> None:
        note = validate_transition(STATUS_IN_PROGRESS, STATUS_RESOLVED, "  Fixed DNS cache.  ")
        self.assertEqual(note, "Fixed DNS cache.")

    def test_reject_open_directly_to_resolved(self) -> None:
        with self.assertRaises(WorkflowValidationError):
            validate_transition(STATUS_OPEN, STATUS_RESOLVED, "Tried skipping In Progress")

    def test_reject_backward_transition(self) -> None:
        with self.assertRaises(WorkflowValidationError):
            validate_transition(STATUS_IN_PROGRESS, STATUS_OPEN, None)

    def test_reject_from_resolved(self) -> None:
        with self.assertRaises(WorkflowValidationError):
            validate_transition(STATUS_RESOLVED, STATUS_IN_PROGRESS, None)

    def test_reject_blank_resolution_note(self) -> None:
        with self.assertRaises(WorkflowValidationError):
            validate_transition(STATUS_IN_PROGRESS, STATUS_RESOLVED, "   \n  ")

    def test_history_comment_roundtrip_with_html_wrapper(self) -> None:
        content = build_history_comment_content(
            from_status=STATUS_IN_PROGRESS,
            to_status=STATUS_RESOLVED,
            timestamp="2026-12-30T08:00:00+00:00",
            resolution_note="Reinstalled package",
        )
        parsed = parse_history_comment(
            {"name": "CMT-001", "content": f"<div><p>{content}</p></div>"}
        )
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed["from_status"], STATUS_IN_PROGRESS)
        self.assertEqual(parsed["to_status"], STATUS_RESOLVED)
        self.assertEqual(parsed["resolution_note"], "Reinstalled package")

    def test_strip_html(self) -> None:
        self.assertEqual(strip_html("<p>Hello <b>world</b></p>"), "Hello world")


class ConsistencyRollbackTests(unittest.TestCase):
    def _make_settings(self) -> Settings:
        return Settings(
            frappe_url="http://frappe.test",
            frappe_site_host=None,
            frappe_api_key="key123",
            frappe_api_secret="secret456",
            frappe_timeout_seconds=5.0,
            cors_origins=["http://localhost:5173"],
        )

    def test_status_rollback_when_history_comment_fails(self) -> None:
        recorded_requests: list[tuple[str, str, dict | None]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content.decode()) if request.content else None
            recorded_requests.append((request.method, request.url.path, body))
            if request.method == "PUT" and "HD%20Ticket" in request.url.raw_path.decode():
                return httpx.Response(200, json={"data": {"name": "HD-TICK-1", **(body or {})}})
            if request.method == "POST" and request.url.path.endswith("/Comment"):
                return httpx.Response(500, json={"exception": "Simulated DB error"})
            return httpx.Response(404, json={})

        client = FrappeClient(self._make_settings(), transport=httpx.MockTransport(handler))

        with self.assertRaises(FrappeConsistencyError) as ctx:
            asyncio.run(
                client.apply_status_change(
                    ticket_id="HD-TICK-1",
                    previous_status=STATUS_IN_PROGRESS,
                    previous_resolution_details="",
                    target_status=STATUS_RESOLVED,
                    resolution_note="Cleared stale lock file",
                )
            )

        self.assertTrue(ctx.exception.rolled_back)
        # 1) PUT to Resolved, 2) POST Comment fails, 3) PUT rollback to In Progress
        self.assertEqual(len(recorded_requests), 3)
        self.assertEqual(recorded_requests[0][0], "PUT")
        self.assertEqual(recorded_requests[0][2]["status"], STATUS_RESOLVED)
        self.assertEqual(recorded_requests[1][0], "POST")
        self.assertEqual(recorded_requests[2][0], "PUT")
        self.assertEqual(recorded_requests[2][2]["status"], STATUS_IN_PROGRESS)
        self.assertEqual(recorded_requests[2][2]["resolution_details"], "")


if __name__ == "__main__":
    unittest.main()
