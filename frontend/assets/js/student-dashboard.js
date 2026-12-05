import {
  apiRequest,
  escapeHtml,
  performLogout,
  requireRole,
  scoreBadgeClass,
  showToast,
  statusBadgeHtml,
} from "/assets/js/api.js";

let dashboardData = null;
let currentMatchFilter = "all";
const applyModal = new bootstrap.Modal(document.getElementById("applyModal"));

function switchView(viewName) {
  document.querySelectorAll(".section-view").forEach((el) => el.classList.remove("active"));
  document.getElementById(`view-${viewName}`).classList.add("active");
  document.querySelectorAll("#sidebarNav .nav-link").forEach((el) => {
    el.classList.toggle("active", el.dataset.view === viewName);
  });
  const titles = {
    overview: "Student Overview",
    matches: "Hybrid AI Matches",
    projects: "Browse Research Projects",
    researchers: "Researcher Directory",
    applications: "My Applications",
    profile: "My Academic Profile",
    notifications: "Notifications & Email Settings",
  };
  document.getElementById("pageTitle").textContent = titles[viewName] || "Dashboard";
  document.getElementById("sidebar").classList.remove("show");
}

function renderAIAnalysis(analysis) {
  const box = document.getElementById("aiProfileSummaryBox");
  if (!analysis) {
    box.innerHTML = `No analysis run yet. Complete your profile and click <strong>Analyze Profile with AI</strong>.`;
    return;
  }
  const sourceBadge =
    analysis.source === "gemini"
      ? `<span class="badge bg-success-subtle text-success-emphasis">Gemini AI (${escapeHtml(analysis.model_name || "")})</span>`
      : `<span class="badge bg-warning-subtle text-warning-emphasis">Deterministic Fallback (Gemini key unavailable)</span>`;

  box.innerHTML = `
    <div class="mb-2 d-flex flex-wrap gap-2 align-items-center">${sourceBadge}
      <span class="badge bg-light text-dark border text-capitalize">Readiness: ${escapeHtml(analysis.academic_readiness_level)}</span>
    </div>
    <p class="mb-2 text-dark">${escapeHtml(analysis.summary)}</p>
    <div class="row g-2 small">
      <div class="col-md-6">
        <strong>Extracted Domains:</strong><br/>
        ${(analysis.extracted_domains || []).map((d) => `<span class="skill-chip">${escapeHtml(d)}</span>`).join("") || "<span class='text-muted'>None</span>"}
      </div>
      <div class="col-md-6">
        <strong>Semantic Keywords:</strong><br/>
        ${(analysis.semantic_keywords || []).slice(0, 10).map((k) => `<span class="skill-chip">${escapeHtml(k)}</span>`).join("") || "<span class='text-muted'>None</span>"}
      </div>
      <div class="col-12 mt-2">
        <strong>Improvement Suggestions:</strong>
        <ul class="mb-0 ps-3">${(analysis.skill_gaps_or_suggestions || []).map((s) => `<li>${escapeHtml(s)}</li>`).join("")}</ul>
      </div>
    </div>
  `;
}

function renderMatchCard(m) {
  const isProject = m.match_type === "student_project";
  const title = isProject ? m.project_title : m.researcher_name;
  const sub = isProject
    ? `${m.project_field} · ${m.researcher_name} (${m.researcher_institution || "Lab"})`
    : `${m.researcher_specialization || "Researcher"} · ${m.researcher_institution || "University"}`;

  const modeBadge = m.used_ai
    ? `<span class="badge bg-primary-subtle text-primary-emphasis"><i class="bi bi-stars me-1"></i>Gemini AI Semantic</span>`
    : `<span class="badge bg-warning-subtle text-warning-emphasis">${escapeHtml(m.fallback_label || "Deterministic Fallback")}</span>`;

  const eligBadge = m.eligibility_passed
    ? `<span class="badge bg-success-subtle text-success-emphasis">Eligible</span>`
    : `<span class="badge bg-danger-subtle text-danger-emphasis">Eligibility Flagged</span>`;

  return `
    <div class="col-lg-6">
      <div class="rc-card p-4 h-100 d-flex flex-column">
        <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
          <div>
            <div class="d-flex flex-wrap gap-1 mb-1">${modeBadge} ${eligBadge}</div>
            <h6 class="fw-bold mb-0">${escapeHtml(title)}</h6>
            <small class="text-muted">${escapeHtml(sub)}</small>
          </div>
          <span class="score-pill ${scoreBadgeClass(m.overall_score)}">${m.overall_score}%</span>
        </div>

        <div class="row g-1 small text-muted my-2 bg-light p-2 rounded">
          <div class="col-6">Field (30%): <strong>${m.research_field_score}%</strong></div>
          <div class="col-6">Skills (25%): <strong>${m.skills_score}%</strong></div>
          <div class="col-6">Interests (20%): <strong>${m.interests_score}%</strong></div>
          <div class="col-6">Academic (15%): <strong>${m.academic_score}%</strong></div>
          <div class="col-6">Availability (10%): <strong>${m.availability_score}%</strong></div>
          <div class="col-6">${escapeHtml(m.academic_compatibility)}</div>
        </div>

        <p class="small text-secondary mb-2">${escapeHtml(m.ai_explanation)}</p>

        <div class="small mb-2">
          <strong>Matching Skills:</strong>
          ${(m.matching_skills || []).length ? m.matching_skills.map((s) => `<span class="skill-chip">${escapeHtml(s)}</span>`).join("") : "<span class='text-muted'>None yet</span>"}
        </div>
        <div class="small mb-3">
          <strong>Missing Skills:</strong>
          ${(m.missing_skills || []).length ? m.missing_skills.map((s) => `<span class="skill-chip skill-chip-missing">${escapeHtml(s)}</span>`).join("") : "<span class='text-success'>All required skills covered</span>"}
        </div>

        <div class="mt-auto d-flex justify-content-between align-items-center">
          <small class="text-muted">${escapeHtml((m.eligibility_reasons || [])[0] || "")}</small>
          ${
            isProject
              ? `<button class="btn btn-rc-primary btn-sm apply-trigger" data-id="${m.project_id}" data-title="${escapeHtml(m.project_title)}" data-meta="${escapeHtml(m.project_field)}">Apply</button>`
              : ""
          }
        </div>
      </div>
    </div>
  `;
}

function populateProfileForm(p) {
  document.getElementById("profFullName").value = p.full_name || "";
  document.getElementById("profEmail").value = p.email || "";
  document.getElementById("profUniversity").value = p.university || "";
  document.getElementById("profDepartment").value = p.department || "";
  document.getElementById("profDegree").value = p.degree_program || "";
  document.getElementById("profLevel").value = p.academic_level || "undergraduate";
  document.getElementById("profCgpa").value = p.cgpa ?? "";
  document.getElementById("profHours").value = p.availability_hours_per_week ?? 15;
  document.getElementById("profInterests").value = p.research_interests_text || "";
  document.getElementById("profTechSkills").value = p.technical_skills_text || "";
  document.getElementById("profProgSkills").value = p.programming_skills_text || "";
  document.getElementById("profLabSkills").value = p.laboratory_skills_text || "";
  document.getElementById("profPrevProjects").value = p.previous_projects || "";
  document.getElementById("profExperience").value = p.research_experience || "";
  document.getElementById("profBio").value = p.academic_biography || "";
  document.getElementById("profAvailable").checked = Boolean(p.is_available);
}

function renderApplications(apps) {
  const container = document.getElementById("myApplicationsList");
  if (!apps.length) {
    container.innerHTML = `<div class="text-muted small">You haven't applied to any research projects yet.</div>`;
    return;
  }
  container.innerHTML = apps
    .map(
      (a) => `
    <div class="border rounded p-3 d-flex flex-wrap justify-content-between align-items-center gap-3">
      <div>
        <div class="d-flex align-items-center gap-2 mb-1">
          <strong>${escapeHtml(a.project_title)}</strong>
          ${statusBadgeHtml(a.status)}
          ${a.match_score_snapshot != null ? `<span class="badge bg-light text-dark border">Match: ${a.match_score_snapshot}%</span>` : ""}
        </div>
        <div class="small text-muted">${escapeHtml(a.project_field)} · ${escapeHtml(a.institution || "University Lab")}</div>
        ${a.reviewer_notes ? `<div class="small text-secondary mt-1"><strong>Reviewer notes:</strong> ${escapeHtml(a.reviewer_notes)}</div>` : ""}
      </div>
      <div>
        ${
          a.status === "pending"
            ? `<button class="btn btn-outline-danger btn-sm withdraw-app-btn" data-id="${a.id}">Withdraw</button>`
            : ""
        }
      </div>
    </div>`
    )
    .join("");
}

async function loadMatches() {
  const matches = await apiRequest(`/api/matches/student?match_type=${encodeURIComponent(currentMatchFilter)}`);
  const container = document.getElementById("matchesList");
  if (!matches.length) {
    container.innerHTML = `<div class="col-12"><div class="rc-card p-4 text-center text-muted">No matches calculated yet. Click "Recalculate Hybrid Matches".</div></div>`;
    return;
  }
  container.innerHTML = matches.map(renderMatchCard).join("");
}

async function loadBrowseProjects(q = "", level = "all") {
  const projects = await apiRequest(`/api/projects?q=${encodeURIComponent(q)}&academic_level=${encodeURIComponent(level)}`);
  const list = document.getElementById("browseProjectsList");
  if (!projects.length) {
    list.innerHTML = `<div class="col-12"><div class="rc-card p-4 text-center text-muted">No matching published projects found.</div></div>`;
    return;
  }
  list.innerHTML = projects
    .map(
      (p) => `
    <div class="col-md-6">
      <div class="rc-card p-4 h-100 d-flex flex-column">
        <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
          <span class="badge bg-primary-subtle text-primary-emphasis">${escapeHtml(p.research_field)}</span>
          <span class="badge bg-light text-dark border text-capitalize">${escapeHtml(p.required_academic_level)}</span>
        </div>
        <h6 class="fw-bold mb-1">${escapeHtml(p.title)}</h6>
        <div class="small text-muted mb-2">${escapeHtml(p.researcher_name)} (${escapeHtml(p.researcher_designation || "Researcher")}) · ${escapeHtml(p.institution || "University")}</div>
        <p class="small text-secondary flex-grow-1">${escapeHtml(p.description)}</p>
        <div class="mb-3">
          ${(p.skills || []).map((s) => `<span class="skill-chip">${escapeHtml(s)}</span>`).join("")}
        </div>
        <div class="d-flex justify-content-between align-items-center small text-muted mb-2">
          <span>Positions: ${p.students_required} · ${p.weekly_hours_expected} hrs/wk</span>
          <span>${p.application_deadline ? "Deadline: " + escapeHtml(p.application_deadline) : ""}</span>
        </div>
        <button class="btn btn-rc-primary btn-sm apply-trigger" data-id="${p.id}" data-title="${escapeHtml(p.title)}" data-meta="${escapeHtml(p.research_field)}">
          Apply to Project
        </button>
      </div>
    </div>`
    )
    .join("");
}

async function loadResearchersDirectory(q = "") {
  const list = await apiRequest(`/api/profiles/researchers?q=${encodeURIComponent(q)}`);
  const el = document.getElementById("researchersDirectoryList");
  if (!list.length) {
    el.innerHTML = `<div class="col-12"><div class="rc-card p-4 text-center text-muted">No researchers found.</div></div>`;
    return;
  }
  el.innerHTML = list
    .map(
      (r) => `
    <div class="col-md-6">
      <div class="rc-card p-4 h-100">
        <div class="d-flex justify-content-between align-items-start mb-1">
          <h6 class="fw-bold mb-0">${escapeHtml(r.full_name)}</h6>
          <span class="badge ${r.accepting_students ? "bg-success-subtle text-success-emphasis" : "bg-secondary-subtle text-secondary-emphasis"}">
            ${r.accepting_students ? "Accepting Students" : "Not Accepting"}
          </span>
        </div>
        <div class="small text-muted mb-2">${escapeHtml(r.designation || "Researcher")} · ${escapeHtml(r.department)} · ${escapeHtml(r.institution)}</div>
        <div class="small mb-2"><strong>Specialization:</strong> ${escapeHtml(r.research_specialization || "—")}</div>
        <div class="small text-secondary mb-2">${escapeHtml(r.research_interests_text || "")}</div>
        <div>${(r.skills || []).map((s) => `<span class="skill-chip">${escapeHtml(s)}</span>`).join("")}</div>
      </div>
    </div>`
    )
    .join("");
}

async function loadNotificationsAndPrefs() {
  const [notifRes, prefRes] = await Promise.all([
    apiRequest("/api/notifications"),
    apiRequest("/api/notifications/email-preferences"),
  ]);
  const badge = document.getElementById("notifBadge");
  if (notifRes.unread_count > 0) {
    badge.textContent = notifRes.unread_count;
    badge.classList.remove("d-none");
  } else {
    badge.classList.add("d-none");
  }

  const list = document.getElementById("notificationsList");
  list.innerHTML = notifRes.items.length
    ? notifRes.items
        .map(
          (n) => `
      <div class="border rounded p-3 ${n.is_read ? "bg-white" : "bg-primary-subtle bg-opacity-25 border-primary-subtle"}">
        <div class="d-flex justify-content-between align-items-start gap-2">
          <div>
            <div class="fw-semibold small">${escapeHtml(n.title)}</div>
            <div class="small text-secondary">${escapeHtml(n.message)}</div>
          </div>
          ${!n.is_read ? `<button class="btn btn-sm btn-outline-primary mark-read-btn" data-id="${n.id}">Read</button>` : ""}
        </div>
      </div>`
        )
        .join("")
    : `<div class="text-muted small">No notifications yet.</div>`;

  document.getElementById("prefOptIn").checked = Boolean(prefRes.email_opt_in);
  document.getElementById("prefMatch").checked = Boolean(prefRes.notify_on_match);
  document.getElementById("prefStatus").checked = Boolean(prefRes.notify_on_status_change);
}

async function refreshDashboard() {
  dashboardData = await apiRequest("/api/dashboards/student");
  const p = dashboardData.profile;
  document.getElementById("sidebarUserName").textContent = p.full_name;
  document.getElementById("sidebarUserSub").textContent = p.university || "Student";
  document.getElementById("statCompletion").textContent = `${dashboardData.profile_completion}%`;
  document.getElementById("statCompletionBar").style.width = `${dashboardData.profile_completion}%`;
  document.getElementById("statProjectsCount").textContent = dashboardData.recommended_projects.length;
  document.getElementById("statResearchersCount").textContent = dashboardData.recommended_researchers.length;
  document.getElementById("statAppsCount").textContent = dashboardData.recent_applications.length;

  const badge = document.getElementById("geminiStatusBadge");
  badge.textContent = dashboardData.gemini_configured ? "Gemini AI: Active" : "Gemini AI: Fallback Mode";
  badge.className = dashboardData.gemini_configured
    ? "badge bg-success-subtle text-success-emphasis border border-success-subtle"
    : "badge bg-warning-subtle text-warning-emphasis border border-warning-subtle";

  renderAIAnalysis(dashboardData.ai_analysis);
  populateProfileForm(p);

  const topProj = document.getElementById("overviewTopProjects");
  topProj.innerHTML = dashboardData.recommended_projects.length
    ? dashboardData.recommended_projects
        .slice(0, 4)
        .map(
          (m) => `
      <div class="border rounded p-3 d-flex justify-content-between align-items-center gap-2">
        <div>
          <div class="fw-semibold">${escapeHtml(m.project_title)}</div>
          <small class="text-muted">${escapeHtml(m.project_field)} · ${m.used_ai ? "Gemini AI" : "Fallback"}</small>
        </div>
        <span class="score-pill ${scoreBadgeClass(m.overall_score)}">${m.overall_score}%</span>
      </div>`
        )
        .join("")
    : `<div class="text-muted small">Click "Run AI Matching" to discover aligned projects.</div>`;

  const recApps = document.getElementById("overviewRecentApps");
  recApps.innerHTML = dashboardData.recent_applications.length
    ? dashboardData.recent_applications
        .slice(0, 5)
        .map(
          (a) => `
      <div class="border rounded p-2 d-flex justify-content-between align-items-center">
        <span class="small fw-medium">${escapeHtml(a.project_title)}</span>
        ${statusBadgeHtml(a.status)}
      </div>`
        )
        .join("")
    : `<div class="text-muted small">No recent applications.</div>`;

  const apps = await apiRequest("/api/applications/student");
  renderApplications(apps);
  await loadMatches();
  await loadBrowseProjects();
  await loadResearchersDirectory();
  await loadNotificationsAndPrefs();
}

async function saveProfilePayload() {
  const cgpaVal = document.getElementById("profCgpa").value;
  return apiRequest("/api/profiles/student/me", {
    method: "PUT",
    body: JSON.stringify({
      full_name: document.getElementById("profFullName").value.trim(),
      email: document.getElementById("profEmail").value.trim(),
      university: document.getElementById("profUniversity").value.trim(),
      department: document.getElementById("profDepartment").value.trim(),
      degree_program: document.getElementById("profDegree").value.trim(),
      academic_level: document.getElementById("profLevel").value,
      cgpa: cgpaVal !== "" ? parseFloat(cgpaVal) : null,
      availability_hours_per_week: parseInt(document.getElementById("profHours").value || "15", 10),
      research_interests: document.getElementById("profInterests").value.trim(),
      technical_skills: document.getElementById("profTechSkills").value.trim(),
      programming_skills: document.getElementById("profProgSkills").value.trim(),
      laboratory_skills: document.getElementById("profLabSkills").value.trim(),
      previous_projects: document.getElementById("profPrevProjects").value.trim(),
      research_experience: document.getElementById("profExperience").value.trim(),
      academic_biography: document.getElementById("profBio").value.trim(),
      is_available: document.getElementById("profAvailable").checked,
    }),
  });
}

async function runAnalyzeProfile() {
  const btn = document.getElementById("analyzeProfileBtn");
  btn.disabled = true;
  btn.textContent = "Analyzing...";
  try {
    const analysis = await apiRequest("/api/ai/analyze/student", { method: "POST" });
    renderAIAnalysis(analysis);
    showToast("Profile analysis completed!", "success");
  } catch (err) {
    showToast(err.message, "danger");
  } finally {
    btn.disabled = false;
    btn.innerHTML = `<i class="bi bi-stars me-1"></i> Analyze Profile with AI`;
  }
}

async function runRefreshMatches() {
  const btns = [document.getElementById("topRefreshMatchesBtn"), document.getElementById("refreshMatchesBtn")];
  btns.forEach((b) => {
    b.disabled = true;
    b.textContent = "Matching...";
  });
  try {
    await apiRequest("/api/matches/student/refresh", { method: "POST" });
    await refreshDashboard();
    showToast("Hybrid matches updated!", "success");
    switchView("matches");
  } catch (err) {
    showToast(err.message, "danger");
  } finally {
    document.getElementById("topRefreshMatchesBtn").disabled = false;
    document.getElementById("topRefreshMatchesBtn").innerHTML = `<i class="bi bi-magic me-1"></i> Run AI Matching`;
    document.getElementById("refreshMatchesBtn").disabled = false;
    document.getElementById("refreshMatchesBtn").innerHTML = `<i class="bi bi-arrow-repeat me-1"></i> Recalculate Hybrid Matches`;
  }
}

async function init() {
  const user = await requireRole("student");
  if (!user) return;

  document.querySelectorAll("#sidebarNav .nav-link").forEach((link) => {
    link.addEventListener("click", () => switchView(link.dataset.view));
  });
  document.getElementById("openSidebarBtn").addEventListener("click", () => document.getElementById("sidebar").classList.add("show"));
  document.getElementById("closeSidebarBtn").addEventListener("click", () => document.getElementById("sidebar").classList.remove("show"));
  document.getElementById("logoutBtn").addEventListener("click", performLogout);
  document.getElementById("goMatchesLink").addEventListener("click", () => switchView("matches"));
  document.getElementById("goAppsLink").addEventListener("click", () => switchView("applications"));
  document.getElementById("analyzeProfileBtn").addEventListener("click", runAnalyzeProfile);
  document.getElementById("topRefreshMatchesBtn").addEventListener("click", runRefreshMatches);
  document.getElementById("refreshMatchesBtn").addEventListener("click", runRefreshMatches);

  document.querySelectorAll(".match-filter-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      document.querySelectorAll(".match-filter-btn").forEach((b) => {
        b.classList.remove("btn-rc-primary", "active");
        b.classList.add("btn-outline-rc-primary");
      });
      btn.classList.add("btn-rc-primary", "active");
      btn.classList.remove("btn-outline-rc-primary");
      currentMatchFilter = btn.dataset.type;
      await loadMatches();
    });
  });

  document.getElementById("studentProfileForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await saveProfilePayload();
      await refreshDashboard();
      showToast("Student profile saved!", "success");
    } catch (err) {
      showToast(err.message, "danger");
    }
  });

  document.getElementById("profileAnalyzeBtn").addEventListener("click", async () => {
    try {
      await saveProfilePayload();
      await runAnalyzeProfile();
      await refreshDashboard();
    } catch (err) {
      showToast(err.message, "danger");
    }
  });

  document.getElementById("projectSearchForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    await loadBrowseProjects(
      document.getElementById("projSearchQuery").value.trim(),
      document.getElementById("projSearchLevel").value
    );
  });

  document.getElementById("researcherSearchForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    await loadResearchersDirectory(document.getElementById("resSearchQuery").value.trim());
  });

  document.body.addEventListener("click", async (e) => {
    const applyBtn = e.target.closest(".apply-trigger");
    if (applyBtn) {
      document.getElementById("applyProjectId").value = applyBtn.dataset.id;
      document.getElementById("applyProjectTitle").textContent = applyBtn.dataset.title;
      document.getElementById("applyProjectMeta").textContent = applyBtn.dataset.meta;
      document.getElementById("applyCoverLetter").value = "";
      applyModal.show();
      return;
    }

    const withdrawBtn = e.target.closest(".withdraw-app-btn");
    if (withdrawBtn) {
      try {
        await apiRequest(`/api/applications/${withdrawBtn.dataset.id}/withdraw`, { method: "POST" });
        await refreshDashboard();
        showToast("Application withdrawn.", "info");
      } catch (err) {
        showToast(err.message, "danger");
      }
      return;
    }

    const readBtn = e.target.closest(".mark-read-btn");
    if (readBtn) {
      await apiRequest(`/api/notifications/${readBtn.dataset.id}/read`, { method: "POST" });
      await loadNotificationsAndPrefs();
    }
  });

  document.getElementById("applyForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiRequest("/api/applications", {
        method: "POST",
        body: JSON.stringify({
          project_id: parseInt(document.getElementById("applyProjectId").value, 10),
          cover_letter: document.getElementById("applyCoverLetter").value.trim(),
        }),
      });
      applyModal.hide();
      await refreshDashboard();
      showToast("Application submitted successfully!", "success");
    } catch (err) {
      showToast(err.message, "danger");
    }
  });

  document.getElementById("markAllReadBtn").addEventListener("click", async () => {
    await apiRequest("/api/notifications/read-all", { method: "POST" });
    await loadNotificationsAndPrefs();
  });

  document.getElementById("emailPrefForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await apiRequest("/api/notifications/email-preferences", {
        method: "PUT",
        body: JSON.stringify({
          email_opt_in: document.getElementById("prefOptIn").checked,
          notify_on_match: document.getElementById("prefMatch").checked,
          notify_on_application: true,
          notify_on_status_change: document.getElementById("prefStatus").checked,
        }),
      });
      showToast("Email preferences updated!", "success");
    } catch (err) {
      showToast(err.message, "danger");
    }
  });

  await refreshDashboard();
}

init();
