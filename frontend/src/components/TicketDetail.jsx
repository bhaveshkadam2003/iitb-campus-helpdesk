import React, { useEffect, useState } from "react";
import StatusBadge from "./StatusBadge.jsx";

function formatTimestamp(iso) {
  if (!iso) return "—";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleString();
}

export default function TicketDetail({
  ticket,
  loading,
  allStatuses,
  onUpdateStatus,
  updating,
}) {
  const [resolutionNote, setResolutionNote] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    setResolutionNote("");
    setError("");
    setSuccess("");
  }, [ticket?.id]);

  async function triggerTransition(targetStatus, noteOverride) {
    setError("");
    setSuccess("");
    const noteToSend = noteOverride !== undefined ? noteOverride : resolutionNote;
    try {
      await onUpdateStatus(ticket.id, {
        status: targetStatus,
        resolution_note: targetStatus === "Resolved" ? noteToSend : null,
      });
      setResolutionNote("");
      setSuccess(`Status updated to ${targetStatus} and recorded in history.`);
    } catch (err) {
      setError(
        `Rejected (${err.status || "error"}): ${err.message || "Could not update status."}`
      );
    }
  }

  if (loading) {
    return (
      <section className="card detail-card">
        <div className="empty-state">Loading ticket details and history...</div>
      </section>
    );
  }

  if (!ticket) {
    return (
      <section className="card detail-card">
        <div className="empty-state">
          Select a ticket from the list to inspect its details, workflow actions, and persisted
          history.
        </div>
      </section>
    );
  }

  const canStart = ticket.allowed_next_statuses?.includes("In Progress");
  const canResolve = ticket.allowed_next_statuses?.includes("Resolved");
  const invalidStatuses = allStatuses.filter(
    (s) => s !== ticket.status && !ticket.allowed_next_statuses?.includes(s)
  );

  return (
    <section className="card detail-card">
      <div className="detail-header">
        <div>
          <div className="detail-id-row">
            <span className="ticket-id">{ticket.id}</span>
            <StatusBadge status={ticket.status} />
          </div>
          <h2>{ticket.title}</h2>
        </div>
      </div>

      <dl className="detail-grid">
        <div>
          <dt>Category (HD Ticket Type)</dt>
          <dd>{ticket.category}</dd>
        </div>
        <div>
          <dt>Requester Email</dt>
          <dd>{ticket.requester_email || "—"}</dd>
        </div>
        <div>
          <dt>Created</dt>
          <dd>{formatTimestamp(ticket.created_at)}</dd>
        </div>
        <div>
          <dt>Last Updated</dt>
          <dd>{formatTimestamp(ticket.updated_at)}</dd>
        </div>
      </dl>

      <div className="detail-section">
        <h3>Description</h3>
        <p className="detail-text">{ticket.description || "No description provided."}</p>
      </div>

      {ticket.resolution_note && (
        <div className="detail-section resolution-box">
          <h3>Resolution Note</h3>
          <p className="detail-text">{ticket.resolution_note}</p>
        </div>
      )}

      <div className="detail-section workflow-box">
        <h3>Workflow Actions</h3>
        <p className="muted-small">
          Allowed path: <strong>Open → In Progress → Resolved</strong>. Rules are enforced on
          the Python API before writing to Frappe.
        </p>

        {canStart && (
          <button
            className="btn btn-primary"
            onClick={() => triggerTransition("In Progress", null)}
            disabled={updating}
          >
            {updating ? "Updating..." : "Move to In Progress"}
          </button>
        )}

        {canResolve && (
          <div className="resolve-controls">
            <label>
              <span>Resolution Note (required)</span>
              <textarea
                rows={3}
                placeholder="Explain how the issue was resolved..."
                value={resolutionNote}
                onChange={(e) => setResolutionNote(e.target.value)}
              />
            </label>
            <button
              className="btn btn-success"
              onClick={() => triggerTransition("Resolved")}
              disabled={updating}
            >
              {updating ? "Resolving..." : "Resolve Ticket"}
            </button>
          </div>
        )}

        {!canStart && !canResolve && (
          <div className="muted-small">
            This ticket is <strong>Resolved</strong>. No further transitions are permitted.
          </div>
        )}

        {error && (
          <div className="alert alert-error" role="alert">
            {error}
          </div>
        )}
        {success && (
          <div className="alert alert-success" role="status">
            {success}
          </div>
        )}

        <details className="verifier-panel">
          <summary>Demo helper: test rejected actions against Python API</summary>
          <p className="muted-small">
            Sends invalid requests straight to <code>PATCH /api/tickets/{ticket.id}/status</code>{" "}
            so you can verify server-side rejection (HTTP 400).
          </p>
          <div className="verifier-actions">
            {invalidStatuses.map((target) => (
              <button
                key={target}
                type="button"
                className="btn btn-outline-danger btn-sm"
                disabled={updating}
                onClick={() => triggerTransition(target, "Test note")}
              >
                Try {ticket.status} → {target}
              </button>
            ))}
            {canResolve && (
              <button
                type="button"
                className="btn btn-outline-danger btn-sm"
                disabled={updating}
                onClick={() => triggerTransition("Resolved", "   ")}
              >
                Try Resolve with blank note
              </button>
            )}
          </div>
        </details>
      </div>

      <div className="detail-section">
        <h3>Status History (Persisted in Frappe)</h3>
        {!ticket.history || ticket.history.length === 0 ? (
          <p className="muted-small">No history entries found for this ticket.</p>
        ) : (
          <ol className="timeline">
            {ticket.history.map((entry, idx) => (
              <li key={entry.id || `${entry.timestamp}-${idx}`} className="timeline-item">
                <div className="timeline-dot" />
                <div className="timeline-body">
                  <div className="timeline-title">
                    {entry.from_status ? (
                      <>
                        <span>{entry.from_status}</span>
                        <span className="arrow"> → </span>
                        <StatusBadge status={entry.to_status} />
                      </>
                    ) : (
                      <>
                        <span>Created as </span>
                        <StatusBadge status={entry.to_status} />
                      </>
                    )}
                  </div>
                  <div className="timeline-time">{formatTimestamp(entry.timestamp)}</div>
                  {entry.resolution_note && (
                    <div className="timeline-note">Note: {entry.resolution_note}</div>
                  )}
                </div>
              </li>
            ))}
          </ol>
        )}
      </div>
    </section>
  );
}
