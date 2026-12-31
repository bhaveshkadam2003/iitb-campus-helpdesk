import React from "react";
import StatusBadge from "./StatusBadge.jsx";

function formatShortDate(iso) {
  if (!iso) return "—";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function TicketList({
  tickets,
  statuses,
  categories,
  statusFilter,
  categoryFilter,
  onStatusFilterChange,
  onCategoryFilterChange,
  onRefresh,
  selectedId,
  onSelect,
  loading,
}) {
  return (
    <section className="card">
      <div className="card-header">
        <h2>Tickets ({tickets.length})</h2>
        <button className="btn btn-ghost btn-sm" onClick={onRefresh} disabled={loading}>
          {loading ? "Loading..." : "Refresh"}
        </button>
      </div>

      <div className="filters">
        <label>
          <span>Status</span>
          <select value={statusFilter} onChange={(e) => onStatusFilterChange(e.target.value)}>
            <option value="">All statuses</option>
            {statuses.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>

        <label>
          <span>Category</span>
          <select value={categoryFilter} onChange={(e) => onCategoryFilterChange(e.target.value)}>
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>
      </div>

      {tickets.length === 0 ? (
        <div className="empty-state">
          {loading
            ? "Fetching tickets from Frappe via Python API..."
            : "No tickets match the selected filters."}
        </div>
      ) : (
        <ul className="ticket-list">
          {tickets.map((ticket) => {
            const isSelected = ticket.id === selectedId;
            return (
              <li key={ticket.id}>
                <button
                  type="button"
                  className={`ticket-item ${isSelected ? "ticket-item-selected" : ""}`}
                  onClick={() => onSelect(ticket.id)}
                >
                  <div className="ticket-item-top">
                    <span className="ticket-id">{ticket.id}</span>
                    <StatusBadge status={ticket.status} />
                  </div>
                  <div className="ticket-title">{ticket.title}</div>
                  <div className="ticket-meta">
                    <span>{ticket.category}</span>
                    <span>•</span>
                    <span>{formatShortDate(ticket.created_at)}</span>
                  </div>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
