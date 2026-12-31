import React, { useCallback, useEffect, useState } from "react";
import {
  createTicket,
  fetchHealth,
  fetchMeta,
  fetchTicketDetail,
  fetchTickets,
  getApiBaseUrl,
  updateTicketStatus,
} from "./api.js";
import TicketDetail from "./components/TicketDetail.jsx";
import TicketForm from "./components/TicketForm.jsx";
import TicketList from "./components/TicketList.jsx";

const DEFAULT_CATEGORIES = [
  "Software Installation",
  "Account & Access",
  "Network & VPN",
  "Academic Portal",
  "Bug Report",
  "Other",
];
const DEFAULT_STATUSES = ["Open", "In Progress", "Resolved"];

export default function App() {
  const [health, setHealth] = useState(null);
  const [categories, setCategories] = useState(DEFAULT_CATEGORIES);
  const [statuses, setStatuses] = useState(DEFAULT_STATUSES);

  const [tickets, setTickets] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [loadingList, setLoadingList] = useState(false);

  const [selectedId, setSelectedId] = useState(null);
  const [selectedTicket, setSelectedTicket] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [updatingStatus, setUpdatingStatus] = useState(false);
  const [bannerError, setBannerError] = useState("");

  const loadHealthAndMeta = useCallback(async () => {
    try {
      const [h, m] = await Promise.all([fetchHealth(), fetchMeta()]);
      setHealth(h);
      if (Array.isArray(m.categories) && m.categories.length) setCategories(m.categories);
      if (Array.isArray(m.statuses) && m.statuses.length) setStatuses(m.statuses);
    } catch (err) {
      setHealth({
        status: "down",
        python_api: "unreachable",
        frappe_connected: false,
        frappe_message: `Cannot reach Python API at ${getApiBaseUrl()}: ${err.message}`,
      });
    }
  }, []);

  const loadTickets = useCallback(async () => {
    setLoadingList(true);
    setBannerError("");
    try {
      const rows = await fetchTickets({
        status: statusFilter,
        category: categoryFilter,
      });
      setTickets(rows);
    } catch (err) {
      setBannerError(err.message || "Failed to load tickets.");
    } finally {
      setLoadingList(false);
    }
  }, [statusFilter, categoryFilter]);

  const loadDetail = useCallback(async (ticketId) => {
    if (!ticketId) {
      setSelectedTicket(null);
      return;
    }
    setLoadingDetail(true);
    try {
      const detail = await fetchTicketDetail(ticketId);
      setSelectedTicket(detail);
    } catch (err) {
      setBannerError(err.message || "Failed to load ticket details.");
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    loadHealthAndMeta();
  }, [loadHealthAndMeta]);

  useEffect(() => {
    loadTickets();
  }, [loadTickets]);

  useEffect(() => {
    loadDetail(selectedId);
  }, [selectedId, loadDetail]);

  async function handleCreateTicket(payload) {
    setSubmitting(true);
    try {
      const created = await createTicket(payload);
      await loadTickets();
      setSelectedId(created.id);
      setSelectedTicket(created);
      return created;
    } finally {
      setSubmitting(false);
    }
  }

  async function handleUpdateStatus(ticketId, payload) {
    setUpdatingStatus(true);
    try {
      const updated = await updateTicketStatus(ticketId, payload);
      setSelectedTicket(updated);
      await loadTickets();
      return updated;
    } finally {
      setUpdatingStatus(false);
    }
  }

  const isHealthy = health?.frappe_connected === true;

  return (
    <div className="page">
      <header className="topbar">
        <div>
          <div className="brand-kicker">IIT Bombay • Application Software Centre</div>
          <h1>Campus Software Helpdesk</h1>
          <p className="subtitle">
            React UI → Python FastAPI → Frappe Helpdesk (system of record)
          </p>
        </div>

        <div className={`health-pill ${isHealthy ? "health-ok" : "health-warn"}`}>
          <span className="health-dot" />
          <div>
            <div className="health-title">
              {isHealthy ? "Frappe Connected" : "Backend Check Needed"}
            </div>
            <div className="health-sub">
              {health ? health.frappe_message : "Checking Python API..."}
            </div>
          </div>
          <button className="btn btn-ghost btn-sm" onClick={loadHealthAndMeta}>
            Recheck
          </button>
        </div>
      </header>

      {bannerError && (
        <div className="alert alert-error top-banner" role="alert">
          {bannerError}
        </div>
      )}

      <main className="layout">
        <div className="left-col">
          <TicketForm
            categories={categories}
            onSubmit={handleCreateTicket}
            submitting={submitting}
          />
          <TicketList
            tickets={tickets}
            statuses={statuses}
            categories={categories}
            statusFilter={statusFilter}
            categoryFilter={categoryFilter}
            onStatusFilterChange={setStatusFilter}
            onCategoryFilterChange={setCategoryFilter}
            onRefresh={loadTickets}
            selectedId={selectedId}
            onSelect={setSelectedId}
            loading={loadingList}
          />
        </div>

        <div className="right-col">
          <TicketDetail
            ticket={selectedTicket}
            loading={loadingDetail}
            allStatuses={statuses}
            onUpdateStatus={handleUpdateStatus}
            updating={updatingStatus}
          />
        </div>
      </main>
    </div>
  );
}
