/**
 * INTERVIEWIQ AI Resume Analyzer controller.
 * - Handles PDF/DOCX multipart upload with CSRF protection
 * - Renders extracted Skills, Education, Projects, Experience, and Resume Questions
 * - Launches live Resume-Based AI Interviews directly into /interview/<id>
 */
document.addEventListener("DOMContentLoaded", async () => {
  const aiBadge = document.getElementById("resume-ai-badge");
  const configAlert = document.getElementById("resume-config-alert");
  const configMsg = document.getElementById("resume-config-message");

  const uploadForm = document.getElementById("resume-upload-form");
  const fileInput = document.getElementById("resume-file-input");
  const dropzone = document.getElementById("resume-dropzone");
  const fileLabel = document.getElementById("selected-file-label");
  const uploadBtn = document.getElementById("upload-resume-btn");

  const savedList = document.getElementById("saved-resumes-list");
  const countBadge = document.getElementById("resume-count-badge");
  const reportSection = document.getElementById("resume-report-section");
  const startInterviewBtn = document.getElementById("start-resume-interview-btn");
  const regenBtn = document.getElementById("regen-questions-btn");
  const logoutBtn = document.getElementById("logout-btn");

  const avatarEl = document.getElementById("res-avatar");
  const nameEl = document.getElementById("res-user-name");
  if (avatarEl && nameEl) {
    avatarEl.textContent = window.InterviewIQ.getInitials(nameEl.textContent);
  }

  let resumesCache = [];
  let activeResume = null;

  function renderChips(container, items, isGap = false) {
    if (!container) return;
    container.innerHTML = "";
    if (!items || items.length === 0) {
      const span = document.createElement("span");
      span.className = "small text-secondary";
      span.textContent = "None identified";
      container.appendChild(span);
      return;
    }
    items.forEach((item) => {
      const chip = document.createElement("span");
      chip.className = `skill-chip${isGap ? " skill-chip-gap" : ""}`;
      chip.textContent = item;
      container.appendChild(chip);
    });
  }

  function renderStructuredList(container, items, emptyText, mapper) {
    if (!container) return;
    container.innerHTML = "";
    if (!items || items.length === 0) {
      const p = document.createElement("p");
      p.className = "small text-secondary mb-0";
      p.textContent = emptyText;
      container.appendChild(p);
      return;
    }
    items.forEach((item) => {
      const card = document.createElement("div");
      card.className = "detail-item-card";
      mapper(card, item);
      container.appendChild(card);
    });
  }

  function renderQuestions(questions) {
    const container = document.getElementById("rep-questions");
    if (!container) return;
    container.innerHTML = "";
    if (!questions || questions.length === 0) {
      const p = document.createElement("p");
      p.className = "small text-secondary mb-0";
      p.textContent = "No questions generated yet.";
      container.appendChild(p);
      return;
    }
    questions.forEach((q, idx) => {
      const card = document.createElement("div");
      card.className = "detail-item-card";
      const top = document.createElement("div");
      top.className = "d-flex flex-wrap justify-content-between align-items-center gap-2 mb-1";
      const topic = document.createElement("strong");
      topic.className = "small text-info";
      topic.textContent = `Q${idx + 1} • ${q.topic || "Resume Topic"}`;
      const diff = document.createElement("span");
      diff.className = "score-badge";
      diff.textContent = q.difficulty || "Medium";
      top.append(topic, diff);

      const qText = document.createElement("p");
      qText.className = "text-white small fw-semibold mb-1";
      qText.textContent = q.question_text || "";

      const rationale = document.createElement("p");
      rationale.className = "text-secondary small mb-0";
      rationale.textContent = q.rationale || "";

      card.append(top, qText, rationale);
      container.appendChild(card);
    });
  }

  function renderReport(resume) {
    activeResume = resume;
    reportSection?.classList.remove("d-none");

    const details = resume.details || {};
    const analysis = resume.analysis || {};

    document.getElementById("rep-role-badge").textContent = resume.target_role || "Software Engineer";
    document.getElementById("rep-filename").textContent = resume.original_filename;
    document.getElementById("rep-summary").textContent =
      details.summary_text || analysis.summary_text || "Resume parsed and analyzed.";
    document.getElementById("rep-ats-score").innerHTML = `${resume.ats_score ?? "--"}<span>/100</span>`;

    renderChips(document.getElementById("rep-skills"), details.skills || resume.parsed_skills || []);
    renderChips(
      document.getElementById("rep-matched"),
      details.matched_keywords || analysis.matched_keywords || []
    );
    renderChips(
      document.getElementById("rep-missing"),
      details.missing_keywords || analysis.missing_keywords || [],
      true
    );

    renderStructuredList(
      document.getElementById("rep-education"),
      details.education || analysis.education || [],
      "No education entries extracted.",
      (card, edu) => {
        const title = document.createElement("strong");
        title.className = "d-block text-white small";
        title.textContent = edu.degree || "Degree";
        const sub = document.createElement("span");
        sub.className = "d-block text-info small";
        sub.textContent = [edu.institution, edu.year].filter(Boolean).join(" • ");
        const det = document.createElement("p");
        det.className = "small text-secondary mb-0 mt-1";
        det.textContent = edu.details || "";
        card.append(title, sub, det);
      }
    );

    renderStructuredList(
      document.getElementById("rep-projects"),
      details.projects || analysis.projects || [],
      "No project entries extracted.",
      (card, proj) => {
        const title = document.createElement("strong");
        title.className = "d-block text-white small";
        title.textContent = proj.name || "Project";
        const stack = document.createElement("span");
        stack.className = "d-block text-info small mb-1";
        stack.textContent = Array.isArray(proj.tech_stack) ? proj.tech_stack.join(", ") : "";
        const ul = document.createElement("ul");
        ul.className = "small text-secondary mb-0 ps-3";
        (proj.highlights || []).forEach((h) => {
          const li = document.createElement("li");
          li.textContent = h;
          ul.appendChild(li);
        });
        card.append(title, stack, ul);
      }
    );

    renderStructuredList(
      document.getElementById("rep-experience"),
      details.experience || analysis.experience || [],
      "No experience entries extracted.",
      (card, exp) => {
        const title = document.createElement("strong");
        title.className = "d-block text-white small";
        title.textContent = exp.role || "Role";
        const sub = document.createElement("span");
        sub.className = "d-block text-info small mb-1";
        sub.textContent = [exp.company, exp.duration].filter(Boolean).join(" • ");
        const ul = document.createElement("ul");
        ul.className = "small text-secondary mb-0 ps-3";
        (exp.highlights || []).forEach((h) => {
          const li = document.createElement("li");
          li.textContent = h;
          ul.appendChild(li);
        });
        card.append(title, sub, ul);
      }
    );

    renderQuestions(analysis.interview_questions || []);

    const sugList = document.getElementById("rep-suggestions");
    if (sugList) {
      sugList.innerHTML = "";
      (details.improvement_suggestions || analysis.improvement_suggestions || []).forEach((s) => {
        const li = document.createElement("li");
        li.textContent = s;
        sugList.appendChild(li);
      });
    }

    renderSavedList();
  }

  function renderSavedList() {
    if (!savedList) return;
    if (countBadge) countBadge.textContent = `${resumesCache.length} files`;
    savedList.innerHTML = "";

    if (resumesCache.length === 0) {
      const p = document.createElement("p");
      p.className = "empty-note mb-0";
      p.textContent = "No resumes uploaded yet.";
      savedList.appendChild(p);
      return;
    }

    resumesCache.forEach((r) => {
      const row = document.createElement("div");
      row.className = `saved-resume-card${activeResume?.id === r.id ? " active" : ""}`;

      const info = document.createElement("div");
      info.className = "min-w-0";
      const title = document.createElement("strong");
      title.className = "d-block text-white small text-truncate";
      title.textContent = r.original_filename;
      const meta = document.createElement("span");
      meta.className = "small text-secondary";
      meta.textContent = `${r.target_role} • ATS ${r.ats_score ?? "--"}/100`;
      info.append(title, meta);

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "goal-delete-btn";
      delBtn.setAttribute("aria-label", `Delete ${r.original_filename}`);
      delBtn.innerHTML = "&times;";
      delBtn.addEventListener("click", async (e) => {
        e.stopPropagation();
        try {
          await window.InterviewIQ.request(`/api/resumes/${r.id}`, { method: "DELETE" });
          resumesCache = resumesCache.filter((item) => item.id !== r.id);
          if (activeResume?.id === r.id) {
            activeResume = resumesCache[0] || null;
            if (activeResume) {
              renderReport(activeResume);
            } else {
              reportSection?.classList.add("d-none");
            }
          }
          renderSavedList();
          window.InterviewIQ.showToast("Resume deleted.");
        } catch (err) {
          window.InterviewIQ.showToast(err.message || "Could not delete resume.", true);
        }
      });

      row.addEventListener("click", () => renderReport(r));
      row.append(info, delBtn);
      savedList.appendChild(row);
    });
  }

  // Drag & drop + file label update
  fileInput?.addEventListener("change", () => {
    const f = fileInput.files?.[0];
    if (f && fileLabel) {
      fileLabel.textContent = `${f.name} (${Math.max(1, Math.round(f.size / 1024))} KB)`;
    }
  });

  if (dropzone && fileInput) {
    ["dragenter", "dragover"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.add("drag-over");
      });
    });
    ["dragleave", "drop"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.remove("drag-over");
      });
    });
    dropzone.addEventListener("drop", (e) => {
      const files = e.dataTransfer?.files;
      if (files && files.length > 0) {
        fileInput.files = files;
        fileInput.dispatchEvent(new Event("change"));
      }
    });
  }

  // Check Gemini status
  try {
    const status = await window.InterviewIQ.request("/api/resumes/status");
    if (status.gemini_configured) {
      if (aiBadge) aiBadge.textContent = `AI Ready • ${status.model}`;
      configAlert?.classList.add("d-none");
    } else {
      if (aiBadge) aiBadge.textContent = "AI Key Missing";
      if (configMsg) configMsg.textContent = status.message;
      configAlert?.classList.remove("d-none");
      if (uploadBtn) uploadBtn.disabled = true;
    }
  } catch (err) {
    if (err.status === 401) {
      window.location.replace("/login");
      return;
    }
  }

  // Load existing uploaded resumes
  try {
    const res = await window.InterviewIQ.request("/api/resumes");
    resumesCache = res.resumes || [];
    renderSavedList();
    if (resumesCache.length > 0) {
      renderReport(resumesCache[0]);
    }
  } catch {
    // Handled above if 401
  }

  uploadForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const file = fileInput?.files?.[0];
    if (!file) {
      window.InterviewIQ.showToast("Please choose a PDF or DOCX resume file.", true);
      return;
    }

    const formData = new FormData();
    formData.append("resume", file);
    formData.append("target_role", document.getElementById("resume-target-role").value.trim());
    formData.append("job_description", document.getElementById("resume-jd").value.trim());

    uploadBtn.disabled = true;
    const orig = uploadBtn.textContent;
    uploadBtn.textContent = "Parsing & Analyzing with Gemini...";

    try {
      const data = await window.InterviewIQ.request("/api/resumes/upload", {
        method: "POST",
        body: formData,
      });
      resumesCache.unshift(data.resume);
      renderReport(data.resume);
      uploadForm.reset();
      if (fileLabel) fileLabel.textContent = "Choose a PDF resume or drag & drop here";
      window.InterviewIQ.showToast("Resume analyzed and questions generated!");
    } catch (err) {
      if (err.status === 503) {
        if (configMsg) configMsg.textContent = err.message;
        configAlert?.classList.remove("d-none");
      }
      window.InterviewIQ.showToast(err.message || "Resume analysis failed.", true);
    } finally {
      uploadBtn.disabled = false;
      uploadBtn.textContent = orig;
    }
  });

  regenBtn?.addEventListener("click", async () => {
    if (!activeResume) return;
    regenBtn.disabled = true;
    try {
      const res = await window.InterviewIQ.request(`/api/resumes/${activeResume.id}/questions`, {
        method: "POST",
        body: JSON.stringify({ count: 5 }),
      });
      activeResume.analysis = activeResume.analysis || {};
      activeResume.analysis.interview_questions = res.interview_questions;
      renderQuestions(res.interview_questions);
      window.InterviewIQ.showToast("Generated fresh resume-based questions!");
    } catch (err) {
      window.InterviewIQ.showToast(err.message || "Could not regenerate questions.", true);
    } finally {
      regenBtn.disabled = false;
    }
  });

  startInterviewBtn?.addEventListener("click", async () => {
    if (!activeResume) return;
    startInterviewBtn.disabled = true;
    const orig = startInterviewBtn.textContent;
    startInterviewBtn.textContent = "Launching Interview...";

    try {
      const state = await window.InterviewIQ.request("/api/interviews/start", {
        method: "POST",
        body: JSON.stringify({
          title: `Resume Mock: ${activeResume.original_filename}`,
          category: "Backend",
          interview_type: "resume_based",
          difficulty: "Medium",
          total_questions: 5,
          resume_id: activeResume.id,
        }),
      });
      window.location.href = `/interview/${state.session.id}`;
    } catch (err) {
      window.InterviewIQ.showToast(err.message || "Could not start resume-based interview.", true);
      startInterviewBtn.disabled = false;
      startInterviewBtn.textContent = orig;
    }
  });

  logoutBtn?.addEventListener("click", async () => {
    try {
      await window.InterviewIQ.request("/api/auth/logout", { method: "POST", body: "{}" });
    } finally {
      window.location.href = "/login";
    }
  });
});
