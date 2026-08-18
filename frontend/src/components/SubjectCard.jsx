import { useState } from "react";
import { api } from "../api";

export default function SubjectCard({ subject, onChange, onDelete }) {
  const [busy, setBusy] = useState(false);
  const [insight, setInsight] = useState(null); // { type: 'skip'|'recovery', data }

  const percent = subject.current_percent ?? 0;
  const onTarget = percent >= (subject.target_percent ?? 75);

  async function mark(status) {
    setBusy(true);
    try {
      await api.markAttendance(subject.id, status);
      setInsight(null);
      onChange();
    } finally {
      setBusy(false);
    }
  }

  async function showSkipImpact() {
    const data = await api.skipImpact(subject.id, 1);
    setInsight({ type: "skip", data });
  }

  async function showRecovery() {
    const data = await api.recovery(subject.id);
    setInsight({ type: "recovery", data });
  }

  return (
    <div className="card">
      <div className="card-header">
        <h3>{subject.name}</h3>
        <button className="icon-btn" onClick={() => onDelete(subject.id)} title="Delete">
          ✕
        </button>
      </div>

      <div className="percent-row">
        <div className={`percent ${onTarget ? "good" : "bad"}`}>{percent}%</div>
        <div className="fraction">
          {subject.attended_classes}/{subject.total_classes} classes
        </div>
      </div>

      <div className="bar">
        <div
          className={`bar-fill ${onTarget ? "good" : "bad"}`}
          style={{ width: `${Math.min(percent, 100)}%` }}
        />
        <div className="target-marker" style={{ left: `${subject.target_percent}%` }} />
      </div>

      <div className="btn-row">
        <button disabled={busy} className="btn present" onClick={() => mark("present")}>
          Present
        </button>
        <button disabled={busy} className="btn absent" onClick={() => mark("absent")}>
          Absent
        </button>
      </div>

      <div className="btn-row secondary">
        <button className="btn ghost" onClick={showSkipImpact}>
          Skip impact
        </button>
        <button className="btn ghost" onClick={showRecovery}>
          Recovery plan
        </button>
      </div>

      {insight && insight.type === "skip" && (
        <div className="insight">
          Skip 1 more class → {insight.data.after_skip_percent}%
          <span className="drop"> (−{insight.data.drop}%)</span>
        </div>
      )}

      {insight && insight.type === "recovery" && (
        <div className="insight">
          {insight.data.already_on_target ? (
            <>
              You're above target. Safe to skip{" "}
              <strong>{insight.data.safe_skips_available}</strong> more class
              {insight.data.safe_skips_available === 1 ? "" : "es"} and stay ≥{" "}
              {subject.target_percent}%.
            </>
          ) : insight.data.classes_needed === null ? (
            <>{insight.data.note}</>
          ) : (
            <>
              Attend the next <strong>{insight.data.classes_needed}</strong> class
              {insight.data.classes_needed === 1 ? "" : "es"} in a row to hit{" "}
              {subject.target_percent}% (→ {insight.data.projected_percent}%).
            </>
          )}
        </div>
      )}
    </div>
  );
}
