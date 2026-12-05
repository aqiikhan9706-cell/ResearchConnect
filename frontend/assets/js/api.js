const RC_TOKEN_KEY = "rc_access_token";
const RC_USER_KEY = "rc_current_user";

export function getToken() {
  return localStorage.getItem(RC_TOKEN_KEY) || "";
}

export function getStoredUser() {
  try {
    const raw = localStorage.getItem(RC_USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function saveSession(token, user) {
  localStorage.setItem(RC_TOKEN_KEY, token);
  localStorage.setItem(RC_USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  localStorage.removeItem(RC_TOKEN_KEY);
  localStorage.removeItem(RC_USER_KEY);
}

export function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function showToast(message, variant = "primary") {
  let stack = document.getElementById("rc-toast-stack");
  if (!stack) {
    stack = document.createElement("div");
    stack.id = "rc-toast-stack";
    stack.className = "toast-stack d-flex flex-column gap-2";
    document.body.appendChild(stack);
  }
  const el = document.createElement("div");
  el.className = `alert alert-${variant} shadow-sm border mb-0 py-2 px-3 d-flex align-items-center justify-content-between gap-3`;
  el.innerHTML = `<span class="small fw-medium">${escapeHtml(message)}</span><button type="button" class="btn-close btn-sm" aria-label="Close"></button>`;
  el.querySelector("button").addEventListener("click", () => el.remove());
  stack.appendChild(el);
  setTimeout(() => {
    if (el.parentNode) el.remove();
  }, 4500);
}

export async function apiRequest(path, options = {}) {
  const token = getToken();
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(path, {
    ...options,
    headers,
  });

  if (response.status === 204) {
    return null;
  }

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  } else {
    data = { detail: await response.text() };
  }

  if (!response.ok) {
    if (response.status === 401) {
      clearSession();
    }
    const detail =
      typeof data?.detail === "string"
        ? data.detail
        : Array.isArray(data?.detail)
        ? data.detail.map((e) => e.msg || JSON.stringify(e)).join("; ")
        : `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return data;
}

export async function requireRole(expectedRole) {
  const token = getToken();
  if (!token) {
    window.location.href = "/login.html";
    return null;
  }
  try {
    const user = await apiRequest("/api/auth/me");
    if (user.role !== expectedRole) {
      window.location.href = redirectPathForRole(user.role);
      return null;
    }
    localStorage.setItem(RC_USER_KEY, JSON.stringify(user));
    return user;
  } catch {
    clearSession();
    window.location.href = "/login.html";
    return null;
  }
}

export function redirectPathForRole(role) {
  if (role === "student") return "/student/dashboard.html";
  if (role === "researcher") return "/researcher/dashboard.html";
  if (role === "admin") return "/admin/dashboard.html";
  return "/index.html";
}

export async function performLogout() {
  try {
    await apiRequest("/api/auth/logout", { method: "POST" });
  } catch {
    // Ignore errors on client logout
  } finally {
    clearSession();
    window.location.href = "/login.html";
  }
}

export function scoreBadgeClass(score) {
  if (score >= 75) return "score-high";
  if (score >= 45) return "score-mid";
  return "score-low";
}

export function statusBadgeHtml(status) {
  const map = {
    pending: "bg-warning-subtle text-warning-emphasis border border-warning-subtle",
    accepted: "bg-success-subtle text-success-emphasis border border-success-subtle",
    rejected: "bg-danger-subtle text-danger-emphasis border border-danger-subtle",
    withdrawn: "bg-secondary-subtle text-secondary-emphasis border border-secondary-subtle",
    published: "bg-success-subtle text-success-emphasis border border-success-subtle",
    draft: "bg-secondary-subtle text-secondary-emphasis border border-secondary-subtle",
    closed: "bg-dark-subtle text-dark-emphasis border border-dark-subtle",
    completed: "bg-primary-subtle text-primary-emphasis border border-primary-subtle",
  };
  const cls = map[status] || "bg-light text-dark";
  return `<span class="badge rounded-pill ${cls} text-capitalize">${escapeHtml(status)}</span>`;
}
