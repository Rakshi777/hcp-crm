import { useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import {
  updateField,
  addMaterial,
  addSample,
  submitForm,
} from "../redux/interactionSlice";

export default function InteractionForm() {
  const [showSuccess, setShowSuccess] = useState(false);
  const dispatch = useDispatch();
  const { form, materialsShared, samplesDistributed, aiSuggestedFollowUps } =
    useSelector((s) => s.interaction);

  const set = (field) => (e) =>
    dispatch(updateField({ field, value: e.target.value }));

  const handleLog = () => {
    dispatch(
      submitForm({
        hcp_name: form.hcpName,
        interaction_type: form.interactionType,
        topics_discussed: form.topicsDiscussed,
        sentiment: form.sentiment,
        outcomes: form.outcomes,
      })
    ).then(() => {
      setShowSuccess(true);
      setTimeout(() => setShowSuccess(false), 3000);
    });
  };

  return (
    <div className="panel">
      <h2>Interaction Details</h2>

      <div className="field-row">
        <div className="field">
          <label>HCP Name</label>
          <input
            placeholder="Search or select HCP..."
            value={form.hcpName}
            onChange={set("hcpName")}
          />
        </div>
        <div className="field">
          <label>Interaction Type</label>
          <select value={form.interactionType} onChange={set("interactionType")}>
            <option>Meeting</option>
            <option>Call</option>
            <option>Email</option>
            <option>Conference</option>
          </select>
        </div>
        <div className="field">
          <label>Date</label>
          <input type="date" value={form.date} onChange={set("date")} />
        </div>
        <div className="field">
          <label>Time</label>
          <input type="time" value={form.time} onChange={set("time")} />
        </div>
        <div className="field full">
          <label>Attendees</label>
          <input
            placeholder="Enter names or search..."
            value={form.attendees}
            onChange={set("attendees")}
          />
        </div>
        <div className="field full">
          <label>Topics Discussed</label>
          <textarea
            placeholder="Enter key discussion points..."
            value={form.topicsDiscussed}
            onChange={set("topicsDiscussed")}
          />
          <button className="btn" style={{ alignSelf: "flex-start" }}>
            🎙 Summarize from Voice Note (Requires Consent)
          </button>
        </div>
      </div>

      <h2>Materials Shared / Samples Distributed</h2>
      <div className="materials-row">
        <div>
          <div className="field">
            <label>Materials Shared</label>
          </div>
          {materialsShared.length === 0 ? (
            <span className="empty">No materials added</span>
          ) : (
            materialsShared.join(", ")
          )}
        </div>
        <button
          className="btn"
          onClick={() => dispatch(addMaterial(prompt("Material name:") || ""))}
        >
          🔍 Search/Add
        </button>
      </div>
      <div className="materials-row">
        <div>
          <div className="field">
            <label>Samples Distributed</label>
          </div>
          {samplesDistributed.length === 0 ? (
            <span className="empty">No samples added</span>
          ) : (
            samplesDistributed.join(", ")
          )}
        </div>
        <button
          className="btn"
          onClick={() => dispatch(addSample(prompt("Sample name:") || ""))}
        >
          + Add Sample
        </button>
      </div>

      <h2>Observed / Inferred HCP Sentiment</h2>
      <div className="sentiment-row" style={{ marginBottom: 16 }}>
        {["positive", "neutral", "negative"].map((s) => (
          <label className="sentiment-option" key={s}>
            <input
              type="radio"
              name="sentiment"
              value={s}
              checked={form.sentiment === s}
              onChange={set("sentiment")}
            />
            <span className={`sentiment-tag ${s}`}>{s}</span>
          </label>
        ))}
      </div>

      <div className="field full" style={{ marginBottom: 14 }}>
        <label>Outcomes</label>
        <textarea
          placeholder="Key outcomes or agreements..."
          value={form.outcomes}
          onChange={set("outcomes")}
        />
      </div>

      <div className="field full" style={{ marginBottom: 6 }}>
        <label>Follow-up Actions</label>
        <textarea
          placeholder="Enter next steps or tasks..."
          value={form.followUpActions}
          onChange={set("followUpActions")}
        />
      </div>

      <div className="suggestions">
        <div className="label">AI Suggested Follow-ups:</div>
        <ul>
          {aiSuggestedFollowUps.map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ul>
      </div>

      <div style={{ marginTop: 16, textAlign: "right" }}>
        <button className="btn log" onClick={handleLog}>
          Log Interaction
        </button>
        {showSuccess && (
          <span style={{ color: "green", marginLeft: "10px", fontWeight: "bold" }}>
            ✓ Logged successfully
          </span>
        )}
      </div>
    </div>
  );
}
