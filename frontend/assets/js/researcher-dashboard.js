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
const projectModal = new bootstrap.Modal(document.getElementById("projectModal"));
const reviewModal = new bootstrap.Modal(document.getElementById("reviewModal"));

function switchView(viewName) {
  document.querySelectorAll(".section-view").forEach((el) => el.classList.remove("active"));
  document.getElementById(`view-${viewName}`).classList.add("active");
  document.querySelectorAll("#sidebarNav .nav-link").forEach((el) => {
    el.classList.toggle("active", el.dataset.view === viewName);
  });
  const titles = {
    overview: "Researcher Overview",
    projects: "Manage Research Projects",
    candidates: "Recommended Students",
    applications: "Student Applications",
    profile: "Researcher Profile",
    notifications: "Notifications & Email Settings",
  };
  document.getElementById("pageTitle").textContent = titles[viewName] || "Dashboard";
  document.getElementById("sidebar").classList.remove("show");
}

function renderAIAnalysis(analysis) {
  const box = document.getElementById("aiResSummaryBox");
  if (!analysis) {
    box.innerHTML = `No analysis run yet. Complete your profile and click <strong>Analyze My Profile</strong>.`;
    return;
  }
  const sourceBadge =
    analysis.source === "gemini"
      ? `<span class="badge bg-success-subtle text-success-emphasis">Gemini AI (${escapeHtml(analysis.model_name || "")})</span>`
      : `<span class="badge bg-warning-subtle text-warning-emphasis">Deterministic Fallback (Gemini key unavailable)</span>`;

  box.innerHTML = `
    <div class="mb-2">${sourceBadge}</div>
    <p class="mb-2 text-dark">${escapeHtml(analysis.summary)}</p>
    <div class="small">
      <strong>Domains:</strong>
      ${(analysis.extracted_domains || []).map((d) => `<span class="skill-chip">${escapeHtml(d)}</span>`).join("")}
    </div>
  `;
}

function populateProfileForm(p) {
  document.getElementById("resFullName").value = p.full_name || "";
  document.getElementById("resDesignation").value = p.designation || "";
  document.getElementById("resInstitution").value = p.institution || "";
  document.getElementById("resDepartment").value = p.department || "";
  document.getElementById("resSpecialization").value = p.research_specialization || "";
  document.getElementById("resInterests").value = p.research_interests_text || "";
  document.getElementById("resTechSkills").value = p.technical_skills_text || "";
  document.getElementById("resPublications").value = p.publications || "";
  document.getElementById("resExperience").value = p.research_experience || "";
  document.getElementById("resCollabPrefs").value = p.collaboration_preferences || "";
  document.getElementById("resAccepting").checked = Boolean(p.accepting_students);
}

function renderProjects(projects) {
  const container = document.getElementById("myProjectsList");
  const candSelect = document.getElementById("candidateProjectFilter");
  const appSelect = document.getElementById("appProjectFilter");

  const opts = `<option value="">All Projects</option>` + projects.map((p) => `<option value="${p.id}">${escapeHtml(p.title)}</option>`).join("");
  candSelect.innerHTML = opts;
  appSelect.innerHTML = opts;

  if (!projects.length) {
    container.innerHTML = `<div class="col-12"><div class="rc-card p-4 text-center text-muted">No projects yet. Click "Create Research Project" to get started.</div></div>`;
    return;
  }

  container.innerHTML = projects
    .map(
      (p) => `
    <div class="col-lg-6">
      <div class="rc-card p-4 h-100 d-flex flex-column">
        <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
          <div>
            ${statusBadgeHtml(p.status)}
            <span class="badge bg-primary-subtle text-primary-emphasis ms-1">${escapeHtml(p.research_field)}</span>
          </div>
          <span class="small text-muted">${p.application_count} applicant(s)</span>
        </div>
        <h6 class="fw-bold mb-1">${escapeHtml(p.title)}</h6>
        <div class="small text-muted mb-2">${escapeHtml(p.institution || "")} · Level: ${escapeHtml(p.required_academic_level)} · ${p.students_required} slot(s)</div>
        <p class="small text-secondary flex-grow-1">${escapeHtml(p.description)}</p>
        <div class="mb-3">${(p.skills || []).map((s) => `<span class="skill-chip">${escapeHtml(s)}</span>`).join("")}</div>
        <div class="d-flex flex-wrap gap-2">
          <button class="btn btn-outline-primary btn-sm edit-proj-btn" data-id="${p.id}">Edit</button>
          ${p.status !== "published" ? `<button class="btn btn-success btn-sm publish-proj-btn" data-id="${p.id}">Publish</button>` : ""}
          <button class="btn btn-outline-rc-primary btn-sm analyze-proj-btn" data-id="${p.id}"><i class="bi bi-cpu me-1"></i>AI Analyze</button>
          <button class="btn btn-outline-danger btn-sm delete-proj-btn ms-auto" data-id="${p.id}">Delete</button>
        </div>
      </div>
    </div>`
    )
    .join("");
}

function renderCandidateCard(m) {
  const modeBadge = m.used_ai
    ? `<span class="badge bg-primary-subtle text-primary-emphasis"><i class="bi bi-stars me-1"></i>Gemini AI</span>`
    : `<span class="badge bg-warning-subtle text-warning-emphasis">${escapeHtml(m.fallback_label || "Fallback")}</span>`;

  return `
    <div class="col-lg-6">
      <div class="rc-card p-4 h-100">
        <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
          <div>
            <div class="mb-1">${modeBadge}</div>
            <h6 class="fw-bold mb-0">${escapeHtml(m.student_name)}</h6>
            <small class="text-muted">${escapeHtml(m.student_university || "University")} · ${escapeHtml(m.student_academic_level)}</small>
            ${m.project_title ? `<div class="small text-rc-primary fw-medium mt-1">For: ${escapeHtml(m.project_title)}</div>` : ""}
          </div>
          <span class="score-pill ${scoreBadgeClass(m.overall_score)}">${m.overall_score}%</span>
        </div>
        <div class="row g-1 small text-muted my-2 bg-light p-2 rounded">
          <div class="col-6">Field (30%): <strong>${m.research_field_score}%</strong></div>
          <div class="col-6">Skills (25%): <strong>${m.skills_score}%</strong></div>
          <div class="col-6">Interests (20%): <strong>${m.interests_score}%</strong></div>
          <div class="col-6">Academic (15%): <strong>${m.academic_score}%</strong></div>
        </div>
        <p class="small text-secondary mb-2">${escapeHtml(m.ai_explanation)}</p>
        <div class="small">
          <strong>Matched Skills:</strong>
          ${(m.matching_skills || []).map((s) => `<span class="skill-chip">${escapeHtml(s)}</span>`).join("") || "<span class='text-muted'>None</span>"}
        </div>
      </div>
    </div>`;
}

async function loadCandidates() {
  const projId = document.getElementById("candidateProjectFilter").value;
  const query = projId ? `?project_id=${encodeURIComponent(projId)}` : "";
  const matches = await apiRequest(`/api/matches/researcher${query}`);
  const el = document.getElementById("candidatesList");
  el.innerHTML = matches.length
    ? matches.map(renderCandidateCard).join("")
    : `<div class="col-12"><div class="rc-card p-4 text-center text-muted">No candidate matches yet. Click "Recalculate Candidate Matches".</div></div>`;
}

async function loadApplications() {
  const projId = document.getElementById("appProjectFilter").value;
  const query = projId ? `?project_id=${encodeURIComponent(projId)}` : "";
  const apps = await apiRequest(`/api/applications/researcher${query}`);
  const el = document.getElementById("researcherAppsList");
  if (!apps.length) {
    el.innerHTML = `<div class="text-muted small">No applications received yet.</div>`;
    return;
  }
  el.innerHTML = apps
    .map(
      (a) => `
    <div class="border rounded p-3">
      <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
        <div>
          <div class="d-flex align-items-center gap-2">
            <strong>${escapeHtml(a.student_name)}</strong>
            ${statusBadgeHtml(a.status)}
            ${a.match_score_snapshot != null ? `<span class="badge bg-primary-subtle text-primary-emphasis">Match: ${a.match_score_snapshot}%</span>` : ""}
          </div>
          <div class="small text-muted">${escapeHtml(a.student_email)} · ${escapeHtml(a.student_university || "")} · ${escapeHtml(a.student_academic_level)} ${a.student_cgpa != null ? "· CGPA " + a.student_cgpa : ""}</div>
          <div class="small fw-medium text-rc-primary mt-1">Project: ${escapeHtml(a.project_title)}</div>
        </div>
        <div class="d-flex gap-2">
          ${
            a.status === "pending"
              ? `
            <button class="btn btn-success btn-sm review-app-btn" data-id="${a.id}" data-decision="accepted" data-name="${escapeHtml(a.student_name)}">Accept</button>
            <button class="btn btn-outline-danger btn-sm review-app-btn" data-id="${a.id}" data-decision="rejected" data-name="${escapeHtml(a.student_name)}">Reject</button>
          `
              : ""
          }
        </div>
      </div>
      <div class="small bg-light p-2 rounded">${escapeHtml(a.cover_letter || "No cover letter provided.")}</div>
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

  document.getElementById("notificationsList").innerHTML = notifRes.items.length
    ? notifRes.items
        .map(
          (n) => `
      <div class="border rounded p-3 ${n.is_read ? "bg-white" : "bg-primary-subtle bg-opacity-25"}">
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
  document.getElementById("prefApp").checked = Boolean(prefRes.notify_on_application);
}

async function refreshDashboard() {
  dashboardData = await apiRequest("/api/dashboards/researcher");
  const p = dashboardData.profile;
  document.getElementById("sidebarUserName").textContent = p.full_name;
  document.getElementById("sidebarUserSub").textContent = p.institution || "Researcher";
  document.getElementById("statCompletion").textContent = `${dashboardData.profile_completion}%`;
  document.getElementById("statCompletionBar").style.width = `${dashboardData.profile_completion}%`;
  document.getElementById("statPublishedCount").textContent = dashboardData.published_count;
  document.getElementById("statTotalProjSub").textContent = `${dashboardData.projects.length} total projects`;
  document.getElementById("statCandidatesCount").textContent = dashboardData.recommended_students.length;
  document.getElementById("statAppsCount").textContent = dashboardData.received_applications.length;

  const badge = document.getElementById("geminiStatusBadge");
  badge.textContent = dashboardData.gemini_configured ? "Gemini AI: Active" : "Gemini AI: Fallback Mode";
  badge.className = dashboardData.gemini_configured
    ? "badge bg-success-subtle text-success-emphasis border border-success-subtle"
    : "badge bg-warning-subtle text-warning-emphasis border border-warning-subtle";

  renderAIAnalysis(dashboardData.ai_analysis);
  populateProfileForm(p);
  renderProjects(dashboardData.projects);

  document.getElementById("overviewTopStudents").innerHTML = dashboardData.recommended_students.length
    ? dashboardData.recommended_students
        .slice(0, 4)
        .map(
          (m) => `
      <div class="border rounded p-3 d-flex justify-content-between align-items-center">
        <div>
          <div class="fw-semibold">${escapeHtml(m.student_name)}</div>
          <small class="text-muted">${escapeHtml(m.project_title || "Profile Match")} · ${escapeHtml(m.student_academic_level)}</small>
        </div>
        <span class="score-pill ${scoreBadgeClass(m.overall_score)}">${m.overall_score}%</span>
      </div>`
        )
        .join("")
    : `<div class="text-muted small">Publish a project and click "Match Students" to rank candidates.</div>`;

  document.getElementById("overviewRecentApps").innerHTML = dashboardData.received_applications.length
    ? dashboardData.received_applications
        .slice(0, 5)
        .map(
          (a) => `
      <div class="border rounded p-2 d-flex justify-content-between align-items-center">
        <span class="small fw-medium">${escapeHtml(a.student_name)} → ${escapeHtml(a.project_title)}</span>
        ${statusBadgeHtml(a.status)}
      </div>`
        )
        .join("")
    : `<div class="text-muted small">No received applications yet.</div>`;

  await loadCandidates();
  await loadApplications();
  await loadNotificationsAndPrefs();
}

function openCreateProjectModal() {
  document.getElementById("projectModalTitle").textContent = "Create Research Project";
  document.getElementById("projId").value = "";
  document.getElementById("projectForm").reset();
  document.getElementById("projInstitution").value = dashboardData?.profile?.institution || "";
  document.getElementById("projDepartment").value = dashboardData?.profile?.department || "";
  document.getElementById("projStatus").value = "published";
  projectModal.show();
}

function openEditProjectModal(projectId) {
  const p = dashboardData.projects.find((item) => item.id === projectId);
  if (!p) return;
  document.getElementById("projectModalTitle").textContent = "Edit Research Project";
  document.getElementById("projId").value = p.id;
  document.getElementById("projTitle").value = p.title;
  document.getElementById("projField").value = p.research_field;
  document.getElementById("projDesc").value = p.description;
  document.getElementById("projSkills").value = p.required_skills_text || "";
  document.getElementById("projLevel").value = p.required_academic_level || "any";
  document.getElementById("projStudentsReq").value = p.students_required || 1;
  document.getElementById("projHours").value = p.weekly_hours_expected || 10;
  document.getElementById("projMinCgpa").value = p.min_cgpa ?? "";
  document.getElementById("projDeadline").value = p.application_deadline || "";
  document.getElementById("projStatus").value = p.status || "draft";
  document.getElementById("projInstitution").value = p.institution || "";
  document.getElementById("projDepartment").value = p.department || "";
  document.getElementById("projExperience").value = p.required_experience || "";
  projectModal.show();
}

async function saveResearcherProfile() {
  return apiRequest("/api/profiles/researcher/me", {
    method: "PUT",
    body: JSON.stringify({
      full_name: document.getElementById("resFullName").value.trim(),
      designation: document.getElementById("resDesignation").value.trim(),
      institution: document.getElementById("resInstitution").value.trim(),
      department: document.getElementById("resDepartment").value.trim(),
      research_specialization: document.getElementById("resSpecialization").value.trim(),
      research_interests: document.getElementById("resInterests").value.trim(),
      technical_skills: document.getElementById("resTechSkills").value.trim(),
      publications: document.getElementById("resPublications").value.trim(),
      research_experience: document.getElementById("resExperience").value.trim(),
      collaboration_preferences: document.getElementById("resCollabPrefs").value.trim(),
      accepting_students: document.getElementById("resAccepting").checked,
    }),
  });
}

async function init() {
  const user = await requireRole("researcher");
  if (!user) return;

  document.querySelectorAll("#sidebarNav .nav-link").forEach((link) => {
    link.addEventListener("click", () => switchView(link.dataset.view));
  });
  document.getElementById("openSidebarBtn").addEventListener("click", () => document.getElementById("sidebar").classList.add("show"));
  document.getElementById("closeSidebarBtn").addEventListener("click", () => document.getElementById("sidebar").classList.remove("show"));
  document.getElementById("logoutBtn").addEventListener("click", performLogout);
  document.getElementById("goCandidatesLink").addEventListener("click", () => switchView("candidates"));
  document.getElementById("goAppsLink").addEventListener("click", () => switchView("applications"));
  document.getElementById("newProjectTopBtn").addEventListener("click", openCreateProjectModal);
  document.getElementById("createProjectBtn").addEventListener("click", openCreateProjectModal);

  document.getElementById("analyzeResProfileBtn").addEventListener("click", async () => {
    try {
      const analysis = await apiRequest("/api/ai/analyze/researcher", { method: "POST" });
      renderAIAnalysis(analysis);
      showToast("Researcher profile analyzed!", "success");
    } catch (err) {
      showToast(err.message, "danger");
    }
  });

  document.getElementById("saveAnalyzeResBtn").addEventListener("click", async () => {
    try {
      await saveResearcherProfile();
      await apiRequest("/api/ai/analyze/researcher", { method: "POST" });
      await refreshDashboard();
      showToast("Profile saved and analyzed!", "success");
    } catch (err) {
      showToast(err.message, "danger");
    }
  });

  document.getElementById("researcherProfileForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await saveResearcherProfile();
      await refreshDashboard();
      showToast("Researcher profile saved!", "success");
    } catch (err) {
      showToast(err.message, "danger");
    }
  });

  document.getElementById("projectForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = document.getElementById("projId").value;
    const minCgpa = document.getElementById("projMinCgpa").value;
    const deadline = document.getElementById("projDeadline").value;
    const body = {
      title: document.getElementById("projTitle").value.trim(),
      research_field: document.getElementById("projField").value.trim(),
      description: document.getElementById("projDesc").value.trim(),
      required_skills: document.getElementById("projSkills").value.trim(),
      required_academic_level: document.getElementById("projLevel").value,
      students_required: parseInt(document.getElementById("projStudentsReq").value || "1", 10),
      weekly_hours_expected: parseInt(document.getElementById("projHours").value || "10", 10),
      min_cgpa: minCgpa !== "" ? parseFloat(minCgpa) : null,
      application_deadline: deadline || null,
      status: document.getElementById("projStatus").value,
      institution: document.getElementById("projInstitution").value.trim(),
      department: document.getElementById("projDepartment").value.trim(),
      required_experience: document.getElementById("projExperience").value.trim(),
    };
    try {
      if (id) {
        await apiRequest(`/api/projects/${id}`, { method: "PUT", body: JSON.stringify(body) });
        showToast("Project updated!", "success");
      } else {
        await apiRequest("/api/projects", { method: "POST", body: JSON.stringify(body) });
        showToast("Project created!", "success");
      }
      projectModal.hide();
      await refreshDashboard();
    } catch (err) {
      showToast(err.message, "danger");
    }
  });

  const runCandidateMatching = async () => {
    try {
      await apiRequest("/api/matches/researcher/refresh", { method: "POST" });
      await refreshDashboard();
      switchView("candidates");
      showToast("Student recommendations updated!", "success");
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  document.getElementById("topMatchStudentsBtn").addEventListener("click", runCandidateMatching);
  document.getElementById("refreshCandidatesBtn").addEventListener("click", runCandidateMatching);
  document.getElementById("candidateProjectFilter").addEventListener("change", loadCandidates);
  document.getElementById("appProjectFilter").addEventListener("change", loadApplications);

  document.body.addEventListener("click", async (e) => {
    const editBtn = e.target.closest(".edit-proj-btn");
    if (editBtn) {
      openEditProjectModal(parseInt(editBtn.dataset.id, 10));
      return;
    }

    const pubBtn = e.target.closest(".publish-proj-btn");
    if (pubBtn) {
      await apiRequest(`/api/projects/${pubBtn.dataset.id}/publish`, { method: "POST" });
      await refreshDashboard();
      showToast("Project published!", "success");
      return;
    }

    const analyzeProjBtn = e.target.closest(".analyze-proj-btn");
    if (analyzeProjBtn) {
      try {
        const res = await apiRequest(`/api/ai/analyze/project/${analyzeProjBtn.dataset.id}`, { method: "POST" });
        showToast(`Project analyzed (${res.source}): ${res.extracted_domains.join(", ")}`, "success");
      } catch (err) {
        showToast(err.message, "danger");
      }
      return;
    }

    const delBtn = e.target.closest(".delete-proj-btn");
    if (delBtn) {
      if (!confirm("Delete this research project permanently?")) return;
      await apiRequest(`/api/projects/${delBtn.dataset.id}`, { method: "DELETE" });
      await refreshDashboard();
      showToast("Project deleted.", "info");
      return;
    }

    const revBtn = e.target.closest(".review-app-btn");
    if (revBtn) {
      document.getElementById("revAppId").value = revBtn.dataset.id;
      document.getElementById("revDecision").value = revBtn.dataset.decision;
      document.getElementById("revSummary").textContent = `${revBtn.dataset.decision.toUpperCase()} application from ${revBtn.dataset.name}?`;
      document.getElementById("revNotes").value = "";
      reviewModal.show();
      return;
    }

    const readBtn = e.target.closest(".mark-read-btn");
    if (readBtn) {
      await apiRequest(`/api/notifications/${readBtn.dataset.id}/read`, { method: "POST" });
      await loadNotificationsAndPrefs();
    }
  });

  document.getElementById("reviewForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const appId = document.getElementById("revAppId").value;
    const status = document.getElementById("revDecision").value;
    try {
      await apiRequest(`/api/applications/${appId}/status`, {
        method: "PATCH",
        body: JSON.stringify({
          status,
          reviewer_notes: document.getElementById("revNotes").value.trim(),
        }),
      });
      reviewModal.hide();
      await refreshDashboard();
      showToast(`Application ${status}!`, "success");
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
    await apiRequest("/api/notifications/email-preferences", {
      method: "PUT",
      body: JSON.stringify({
        email_opt_in: document.getElementById("prefOptIn").checked,
        notify_on_match: document.getElementById("prefMatch").checked,
        notify_on_application: document.getElementById("prefApp").checked,
        notify_on_status_change: true,
      }),
    });
    showToast("Email preferences saved!", "success");
  });

  await refreshDashboard();
}

init();
