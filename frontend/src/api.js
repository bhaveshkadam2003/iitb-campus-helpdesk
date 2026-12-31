/**
 * API client for the Campus Helpdesk React UI.
 *
 * IMPORTANT: All browser requests go ONLY to the Python FastAPI server.
 * Frappe credentials and direct Frappe URLs are never exposed to the browser.
 */

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8001").replace(/\/+$/, "");

async function parseError(response) {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") {
      return data.detail;
    }
    if (Array.isArray(data.detail)) {
      return data.detail
        .map((item) => {
          const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : "";
          return field ? `${field}: ${item.msg}` : item.msg;
        })
        .join(" | ");
    }
  } catch {
    // fall back to HTTP status text
  }
  return `Request failed (${response.status} ${response.statusText})`;
}

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      Accept: "application/json",
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(options.headers || {}),
    },
  });

  if (!response.ok) {
    const message = await parseError(response);
    const err = new Error(message);
    err.status = response.status;
    throw err;
  }

  return response.json();
}

export function getApiBaseUrl() {
  return API_BASE;
}

export function fetchHealth() {
  return request("/api/health");
}

export function fetchMeta() {
  return request("/api/meta");
}

export function fetchTickets({ status = "", category = "" } = {}) {
  const params = new URLSearchParams();
  if (status) params.set("status", status);
  if (category) params.set("category", category);
  const query = params.toString();
  return request(`/api/tickets${query ? `?${query}` : ""}`);
}

export function fetchTicketDetail(ticketId) {
  return request(`/api/tickets/${encodeURIComponent(ticketId)}`);
}

export function createTicket(payload) {
  return request("/api/tickets", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateTicketStatus(ticketId, { status, resolution_note = null }) {
  return request(`/api/tickets/${encodeURIComponent(ticketId)}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status, resolution_note }),
  });
}
