import { useEffect, useState } from "react";
import { api } from "./api";
import SubjectCard from "./components/SubjectCard.jsx";

export default function App() {
  const [subjects, setSubjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [newName, setNewName] = useState("");
  const [target, setTarget] = useState(75);

  async function load() {
    setLoading(true);
    try {
      const data = await api.listSubjects();
      setSubjects(data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function addSubject(e) {
    e.preventDefault();
    if (!newName.trim()) return;
    await api.createSubject({ name: newName.trim(), target_percent: Number(target) });
    setNewName("");
    load();
  }

  async function deleteSubject(id) {
    await api.deleteSubject(id);
    load();
  }

  const overallAttended = subjects.reduce((s, x) => s + (x.attended_classes || 0), 0);
  const overallTotal = subjects.reduce((s, x) => s + (x.total_classes || 0), 0);
  const overallPercent = overallTotal ? Math.round((overallAttended / overallTotal) * 1000) / 10 : 0;

  return (
    <div className="app">
      <header>
        <h1>Attendance Tracker</h1>
        {subjects.length > 0 && (
          <div className="overall">
            Overall: <strong>{overallPercent}%</strong> ({overallAttended}/{overallTotal})
          </div>
        )}
      </header>

      <form className="add-form" onSubmit={addSubject}>
        <input
          placeholder="Subject name (e.g. Engineering Physics-I)"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
        />
        <input
          type="number"
          min="0"
          max="100"
          value={target}
          onChange={(e) => setTarget(e.target.value)}
          title="Target %"
        />
        <button type="submit">Add Subject</button>
      </form>

      {loading ? (
        <p>Loading...</p>
      ) : subjects.length === 0 ? (
        <p className="empty">No subjects yet. Add your first one above.</p>
      ) : (
        <div className="grid">
          {subjects.map((s) => (
            <SubjectCard key={s.id} subject={s} onChange={load} onDelete={deleteSubject} />
          ))}
        </div>
      )}
    </div>
  );
}
