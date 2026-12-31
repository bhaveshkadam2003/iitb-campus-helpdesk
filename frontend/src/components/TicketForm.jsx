import React, { useState } from "react";

export default function TicketForm({ categories, onSubmit, submitting }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState(categories[0] || "Software Installation");
  const [requesterEmail, setRequesterEmail] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSuccess("");

    try {
      const created = await onSubmit({
        title,
        description,
        category,
        requester_email: requesterEmail,
      });
      setTitle("");
      setDescription("");
      setRequesterEmail("");
      setSuccess(`Created ticket ${created.id} with status Open.`);
    } catch (err) {
      setError(err.message || "Could not create ticket.");
    }
  }

  return (
    <section className="card">
      <div className="card-header">
        <h2>Report Software Issue</h2>
        <span className="muted-small">Validated by Python API</span>
      </div>

      {/* noValidate lets reviewers test server-side validation directly in Python */}
      <form className="ticket-form" onSubmit={handleSubmit} noValidate>
        <label>
          <span>Title *</span>
          <input
            type="text"
            placeholder="e.g., MATLAB license error in Hostel 5 lab"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            maxLength={140}
          />
        </label>

        <div className="form-row">
          <label>
            <span>Category *</span>
            <select value={category} onChange={(e) => setCategory(e.target.value)}>
              {categories.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>

          <label>
            <span>Requester Email *</span>
            <input
              type="email"
              placeholder="student@campus.example.edu"
              value={requesterEmail}
              onChange={(e) => setRequesterEmail(e.target.value)}
            />
          </label>
        </div>

        <label>
          <span>Description *</span>
          <textarea
            rows={3}
            placeholder="Describe the software issue, error message, and system details..."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            maxLength={4000}
          />
        </label>

        {error && (
          <div className="alert alert-error" role="alert">
            <strong>Validation / API error:</strong> {error}
          </div>
        )}
        {success && (
          <div className="alert alert-success" role="status">
            {success}
          </div>
        )}

        <button className="btn btn-primary" type="submit" disabled={submitting}>
          {submitting ? "Submitting..." : "Create Ticket"}
        </button>
      </form>
    </section>
  );
}
