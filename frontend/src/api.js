// Swap for your deployed Render URL, same as Plannr's VITE_API_URL pattern
const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

// TEMP: using a fixed uid header for now (see main.py note re: X-UID).
// Once you wire Firebase Auth in, replace getUid() with the real uid
// from onAuthStateChanged and switch backend to verify_token().
function getUid() {
  let uid = localStorage.getItem("temp_uid");
  if (!uid) {
    uid = "local-" + Math.random().toString(36).slice(2, 10);
    localStorage.setItem("temp_uid", uid);
  }
  return uid;
}

async function request(path, options = {}) {
  const res = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-UID": getUid(),
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Request failed: ${res.status}`);
  }
  return res.json();
}

export const api = {
  listSubjects: () => request("/subjects"),
  createSubject: (data) => request("/subjects", { method: "POST", body: JSON.stringify(data) }),
  updateSubject: (id, data) => request(`/subjects/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  deleteSubject: (id) => request(`/subjects/${id}`, { method: "DELETE" }),
  markAttendance: (id, status, count = 1) =>
    request(`/subjects/${id}/mark`, { method: "POST", body: JSON.stringify({ status, count }) }),
  skipImpact: (id, skipCount = 1) => request(`/subjects/${id}/skip-impact?skip_count=${skipCount}`),
  recovery: (id) => request(`/subjects/${id}/recovery`),
};
