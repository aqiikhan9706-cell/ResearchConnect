import {
  apiRequest,
  escapeHtml,
  performLogout,
  requireRole,
  showToast,
  statusBadgeHtml,
} from "/assets/js/api.js";

function switchView(viewName) {
  document.querySelectorAll(".section-view").forEach((el) => el.classList.remove("active"));
  document.getElementById(`view-${viewName}`).classList.add("active");
  document.querySelectorAll("#sidebarNav .nav-link").forEach((el) => {
    el.classList.toggle("active", el.dataset.view === viewName);
  });
}

async function loadAdminData() {
  const data = await apiRequest("/api/dashboards/admin");
  const s = data.stats;
  const statCards = [
    ["Total Users", s.total_users],
    ["Students", s.students],
    ["Researchers", s.researchers],
    ["Published Projects", `${s.published_projects} / ${s.total_projects}`],
    ["Applications", s.total_applications],
    ["AI Analyses Stored", s.ai_analyses],
    ["Matches Computed", s.matches_computed],
  ];
  document.getElementById("adminStatsRow").innerHTML = statCards
    .map(
      ([label, val]) => `
    <div class="col-md-3">
      <div class="rc-card stat-card p-3">
        <div class="small text-muted">${escapeHtml(label)}</div>
        <div class="fs-3 fw-bold text-rc-primary">${escapeHtml(val)}</div>
      </div>
    </div>`
    )
    .join("");

  document.getElementById("adminUsersTable").innerHTML = data.users
    .map(
      (u) => `
    <tr>
      <td>${u.id}</td>
      <td>${escapeHtml(u.full_name)}</td>
      <td>${escapeHtml(u.email)}</td>
      <td class="text-capitalize">${escapeHtml(u.role)}</td>
      <td>${u.is_active ? `<span class="badge bg-success-subtle text-success-emphasis">Active</span>` : `<span class="badge bg-danger-subtle text-danger-emphasis">Inactive</span>`}</td>
      <td>
        ${
          u.role !== "admin"
            ? `<button class="btn btn-sm btn-outline-secondary toggle-user-btn" data-id="${u.id}">${u.is_active ? "Deactivate" : "Activate"}</button>`
            : `<span class="text-muted">Protected</span>`
        }
      </td>
    </tr>`
    )
    .join("");

  document.getElementById("adminProjectsTable").innerHTML = data.projects
    .map(
      (p) => `
    <tr>
      <td>${p.id}</td>
      <td>${escapeHtml(p.title)}</td>
      <td>${escapeHtml(p.researcher_name)}</td>
      <td>${escapeHtml(p.research_field)}</td>
      <td>${statusBadgeHtml(p.status)}</td>
      <td><button class="btn btn-sm btn-outline-danger del-proj-btn" data-id="${p.id}">Delete</button></td>
    </tr>`
    )
    .join("");
}

async function init() {
  const user = await requireRole("admin");
  if (!user) return;

  document.querySelectorAll("#sidebarNav .nav-link").forEach((link) => {
    link.addEventListener("click", () => switchView(link.dataset.view));
  });
  document.getElementById("logoutBtn").addEventListener("click", performLogout);
  document.getElementById("refreshAdminBtn").addEventListener("click", loadAdminData);

  document.body.addEventListener("click", async (e) => {
    const toggleBtn = e.target.closest(".toggle-user-btn");
    if (toggleBtn) {
      await apiRequest(`/api/dashboards/admin/users/${toggleBtn.dataset.id}/toggle-active`, { method: "PATCH" });
      await loadAdminData();
      showToast("User status updated.", "success");
      return;
    }
    const delBtn = e.target.closest(".del-proj-btn");
    if (delBtn) {
      if (!confirm("Delete this project?")) return;
      await apiRequest(`/api/dashboards/admin/projects/${delBtn.dataset.id}`, { method: "DELETE" });
      await loadAdminData();
      showToast("Project removed.", "info");
    }
  });

  await loadAdminData();
}

init();
