import React from "react";

const STATUS_CLASS_MAP = {
  Open: "badge badge-open",
  "In Progress": "badge badge-progress",
  Resolved: "badge badge-resolved",
};

export default function StatusBadge({ status }) {
  const className = STATUS_CLASS_MAP[status] || "badge badge-default";
  return <span className={className}>{status}</span>;
}
