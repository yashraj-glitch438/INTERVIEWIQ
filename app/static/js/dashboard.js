/**
 * INTERVIEWIQ Student Dashboard controller (Bootstrap 5 Offcanvas + Modal + CRUD).
 */
document.addEventListener("DOMContentLoaded", async () => {
  const sidebarEl = document.getElementById("dashSidebar");
  const logoutBtn = document.getElementById("logout-btn");

  const practiceModalEl = document.getElementById("practiceModal");
  const practiceModal =
    practiceModalEl && window.bootstrap
      ? new window.bootstrap.Modal(practiceModalEl)
      : null;
  const openPracticeBtn = document.getElementById("open-practice-btn");
  const practiceForm = document.getElementById("practice-form");
  const launchRecommendedBtn = document.getElementById("launch-recommended-btn");

  const goalCreateForm = document.getElementById("goal-create-form");
  const newGoalInput = document.getElementById("new-goal-title");

  let dashboardState = null;
  let activeCategory = "All";

  function closeOffcanvasIfOpen() {
    if (!sidebarEl || !window.bootstrap) return;
    const instance = window.bootstrap.Offcanvas.getInstance(sidebarEl);
    if (instance) instance.hide();
  }

  document.querySelectorAll(".sidebar-link").forEach((link) => {
    link.addEventListener("click", () => {
      document.querySelectorAll(".sidebar-link").forEach((l) => l.classList.remove("active"));
      link.classList.add("active");
      closeOffcanvasIfOpen();
    });
  });

  function openModal(prefill = null) {
    if (prefill) {
      document.getElementById("practice-title").value = prefill.title;
      document.getElementById("practice-category").value = prefill.category;
      document.getElementById("practice-difficulty").value = prefill.difficulty || "Medium";
    }
    if (practiceModal) {
      practiceModal.show();
      practiceModalEl.addEventListener(
        "shown.bs.modal",
        () => document.getElementById("practice-title")?.focus(),
        { once: true }
      );
    }
  }

  openPracticeBtn?.addEventListener("click", () => openModal());

  function renderProfile(user) {
    const firstName = user.full_name.split(" ")[0] || user.full_name;
    document.getElementById("welcome-heading").textContent = `Welcome back, ${firstName}`;
    const uniText = user.university ? ` • ${user.university}` : "";
    document.getElementById("welcome-meta").textContent = `${user.target_role} • ${user.experience_level}${uniText}`;

    document.getElementById("sidebar-avatar").textContent = window.InterviewIQ.getInitials(user.full_name);
    document.getElementById("sidebar-user-name").textContent = user.full_name;
    document.getElementById("sidebar-user-role").textContent = user.target_role;
    document.getElementById("student-level-badge").textContent = user.target_role;
  }

  function renderStats(stats) {
    document.getElementById("stat-readiness").innerHTML = `${stats.readiness_score}<span>/100</span>`;
    document.getElementById("stat-total-mocks").textContent = String(stats.total_interviews);
    document.getElementById("stat-hours").textContent = `${stats.practice_hours} hrs total practice`;
    document.getElementById("stat-avg-score").innerHTML = `${stats.avg_score}<span>%</span>`;
    document.getElementById("stat-streak").innerHTML = `${stats.streak_days}<span> days</span>`;
  }

  function renderSkills(skills) {
    const list = document.getElementById("skills-list");
    if (!list) return;
    list.innerHTML = "";

    skills.forEach((skill) => {
      const row = document.createElement("div");
      row.className = "skill-item";

      const head = document.createElement("div");
      head.className = "skill-item-head";
      const nameSpan = document.createElement("span");
      nameSpan.textContent = skill.name;
      const valStrong = document.createElement("strong");
      valStrong.textContent = `${skill.score}%`;
      head.append(nameSpan, valStrong);

      const track = document.createElement("div");
      track.className = "skill-track";
      const fill = document.createElement("div");
      fill.className = "skill-fill";
      fill.style.width = `${skill.score}%`;
      track.appendChild(fill);

      row.append(head, track);
      list.appendChild(row);
    });

    if (skills.length > 0) {
      const weakest = [...skills].sort((a, b) => a.score - b.score)[0];
      const recMap = {
        "System Design": {
          category: "System Design",
          title: "Scalable Rate Limiter & Cache Layer",
          desc: "35-minute architecture drill focused on token buckets, Redis partitioning, and latency SLAs.",
        },
        "DSA Coding": {
          category: "DSA Coding",
          title: "Sliding Window & Graph BFS Mastery",
          desc: "40-minute coding round emphasizing optimal O(n) invariants and clear dry runs.",
        },
        Behavioral: {
          category: "Behavioral",
          title: "Ownership & Cross-Team Conflict (STAR)",
          desc: "25-minute structured storytelling drill to sharpen measurable impact framing.",
        },
      };
      const chosen = recMap[weakest.name] || {
        category: weakest.name.includes("Backend") ? "Backend" : "DSA Coding",
        title: `${weakest.name} Targeted Warmup`,
        desc: `Lift your ${weakest.name} score (currently ${weakest.score}%) with a focused AI mock round.`,
      };
      document.getElementById("rec-category").textContent = chosen.category;
      document.getElementById("rec-title").textContent = chosen.title;
      document.getElementById("rec-desc").textContent = chosen.desc;
    }
  }

  function renderSessions(sessions) {
    const tbody = document.getElementById("sessions-tbody");
    if (!tbody) return;
    const filtered =
      activeCategory === "All"
        ? sessions
        : sessions.filter((s) => s.category === activeCategory);

    tbody.innerHTML = "";
    if (filtered.length === 0) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 6;
      td.className = "empty-note";
      td.textContent = `No sessions found in ${activeCategory}.`;
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }

    filtered.forEach((s) => {
      const tr = document.createElement("tr");

      const tdTitle = document.createElement("td");
      tdTitle.className = "session-title-cell";
      const strong = document.createElement("strong");
      strong.textContent = s.title;
      const sub = document.createElement("span");
      sub.textContent = s.conducted_at;
      tdTitle.append(strong, sub);

      const tdCat = document.createElement("td");
      const catBadge = document.createElement("span");
      catBadge.className = "cat-badge";
      catBadge.textContent = s.category;
      tdCat.appendChild(catBadge);

      const tdDiff = document.createElement("td");
      tdDiff.textContent = s.difficulty;

      const tdScore = document.createElement("td");
      const scoreBadge = document.createElement("span");
      scoreBadge.className = "score-badge";
      scoreBadge.textContent = `${s.score}%`;
      tdScore.appendChild(scoreBadge);

      const tdDur = document.createElement("td");
      tdDur.textContent = `${s.duration_mins}m`;

      const tdStatus = document.createElement("td");
      const statusBadge = document.createElement("span");
      statusBadge.className = "status-pill";
      statusBadge.textContent = s.status;
      tdStatus.appendChild(statusBadge);

      tr.append(tdTitle, tdCat, tdDiff, tdScore, tdDur, tdStatus);
      tbody.appendChild(tr);
    });
  }

  function renderGoals(goals) {
    const list = document.getElementById("goals-list");
    const badge = document.getElementById("goals-progress-badge");
    if (!list) return;

    const doneCount = goals.filter((g) => g.completed).length;
    if (badge) badge.textContent = `${doneCount}/${goals.length} done`;

    list.innerHTML = "";
    if (goals.length === 0) {
      const emptyLi = document.createElement("li");
      emptyLi.className = "empty-note";
      emptyLi.textContent = "No study milestones yet. Add one above!";
      list.appendChild(emptyLi);
      return;
    }

    goals.forEach((goal) => {
      const li = document.createElement("li");
      li.className = `goal-item${goal.completed ? " completed" : ""}`;

      const label = document.createElement("label");
      label.className = "goal-main";

      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.checked = goal.completed;
      checkbox.setAttribute("aria-label", goal.title);

      const body = document.createElement("div");
      body.className = "goal-body";
      const strong = document.createElement("strong");
      strong.textContent = goal.title;
      const span = document.createElement("span");
      span.textContent = `${goal.track} • ${goal.due_label}`;
      body.append(strong, span);

      label.append(checkbox, body);
      checkbox.addEventListener("change", async () => {
        try {
          const res = await window.InterviewIQ.request("/api/dashboard/goals/toggle", {
            method: "POST",
            body: JSON.stringify({ goal_id: goal.id }),
          });
          goal.completed = res.completed;
          renderGoals(goals);
          window.InterviewIQ.showToast(
            res.completed ? "Milestone marked complete!" : "Milestone reopened."
          );
        } catch (err) {
          checkbox.checked = !checkbox.checked;
          window.InterviewIQ.showToast(err.message, true);
        }
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "goal-delete-btn";
      delBtn.setAttribute("aria-label", `Delete ${goal.title}`);
      delBtn.innerHTML = "&times;";
      delBtn.addEventListener("click", async () => {
        try {
          await window.InterviewIQ.request(`/api/dashboard/goals/${goal.id}`, {
            method: "DELETE",
          });
          dashboardState.goals = dashboardState.goals.filter((g) => g.id !== goal.id);
          renderGoals(dashboardState.goals);
          window.InterviewIQ.showToast("Milestone removed.");
        } catch (err) {
          window.InterviewIQ.showToast(err.message || "Could not remove milestone.", true);
        }
      });

      li.append(label, delBtn);
      list.appendChild(li);
    });
  }

  async function loadDashboard() {
    try {
      const data = await window.InterviewIQ.request("/api/dashboard");
      dashboardState = data;
      renderProfile(data.user);
      renderStats(data.stats);
      renderSkills(data.skills);
      renderSessions(data.recent_sessions);
      renderGoals(data.goals);
    } catch (err) {
      if (err.status === 401) {
        window.location.replace("/login");
        return;
      }
      window.InterviewIQ.showToast("Unable to load dashboard data.", true);
    }
  }

  document.querySelectorAll("#session-filters .filter-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      document
        .querySelectorAll("#session-filters .filter-pill")
        .forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      activeCategory = btn.dataset.category || "All";
      if (dashboardState) {
        renderSessions(dashboardState.recent_sessions);
      }
    });
  });

  launchRecommendedBtn?.addEventListener("click", () => {
    const title = document.getElementById("rec-title")?.textContent || "Targeted Mock Round";
    const category = document.getElementById("rec-category")?.textContent || "System Design";
    openModal({ title, category, difficulty: "Medium" });
  });

  goalCreateForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const title = newGoalInput?.value.trim() || "";
    if (title.length < 3) {
      window.InterviewIQ.showToast("Goal title must be at least 3 characters.", true);
      return;
    }

    const addBtn = document.getElementById("add-goal-btn");
    if (addBtn) addBtn.disabled = true;
    try {
      const res = await window.InterviewIQ.request("/api/dashboard/goals", {
        method: "POST",
        body: JSON.stringify({
          title,
          track: dashboardState?.user?.target_role || "General",
          due_label: "This week",
        }),
      });
      if (dashboardState) {
        dashboardState.goals.unshift(res.goal);
        renderGoals(dashboardState.goals);
      }
      goalCreateForm.reset();
      window.InterviewIQ.showToast("Study milestone added!");
    } catch (err) {
      window.InterviewIQ.showToast(err.message || "Could not add milestone.", true);
    } finally {
      if (addBtn) addBtn.disabled = false;
    }
  });

  practiceForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const title = document.getElementById("practice-title").value.trim();
    const category = document.getElementById("practice-category").value;
    const difficulty = document.getElementById("practice-difficulty").value;
    const submitBtn = document.getElementById("submit-practice-btn");

    if (title.length < 3) {
      window.InterviewIQ.showToast("Enter a session topic (min. 3 characters).", true);
      return;
    }

    submitBtn.disabled = true;
    try {
      await window.InterviewIQ.request("/api/dashboard/sessions", {
        method: "POST",
        body: JSON.stringify({ title, category, difficulty }),
      });
      practiceModal?.hide();
      practiceForm.reset();
      await loadDashboard();
      window.InterviewIQ.showToast("Mock interview session created!");
    } catch (err) {
      window.InterviewIQ.showToast(err.message || "Could not start session.", true);
    } finally {
      submitBtn.disabled = false;
    }
  });

  logoutBtn?.addEventListener("click", async () => {
    try {
      await window.InterviewIQ.request("/api/logout", { method: "POST", body: "{}" });
    } finally {
      window.location.href = "/login";
    }
  });

  await loadDashboard();
});
