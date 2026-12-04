/**
 * INTERVIEWIQ AI Interview Room controller.
 * - Checks server-side Gemini configuration status (never holds API keys)
 * - Runs one-question-at-a-time setup, answering, evaluation, follow-ups, and final scorecard
 */
document.addEventListener("DOMContentLoaded", async () => {
  const workspace = document.getElementById("interview-workspace");
  const initialSessionId = workspace?.dataset.initialSessionId || "";

  const statusBadge = document.getElementById("gemini-status-badge");
  const configAlert = document.getElementById("gemini-config-alert");
  const configMsg = document.getElementById("gemini-config-message");
  const startBtn = document.getElementById("start-interview-btn");

  const setupPanel = document.getElementById("setup-panel");
  const roomPanel = document.getElementById("room-panel");
  const resultPanel = document.getElementById("result-panel");

  const setupForm = document.getElementById("interview-setup-form");
  const answerForm = document.getElementById("answer-form");
  const answerInput = document.getElementById("answer-input");
  const submitAnswerBtn = document.getElementById("submit-answer-btn");
  const finishEarlyBtn = document.getElementById("finish-early-btn");

  const turnFeedbackBox = document.getElementById("turn-feedback-box");
  const nextQuestionBtn = document.getElementById("next-question-btn");
  const voiceBtn = document.getElementById("voice-btn");
  const logoutBtn = document.getElementById("logout-btn");

  const avatarEl = document.getElementById("int-avatar");
  const userNameEl = document.getElementById("int-user-name");
  if (avatarEl && userNameEl) {
    avatarEl.textContent = window.InterviewIQ.getInitials(userNameEl.textContent);
  }

  let activeState = null;
  let pendingNextQuestion = null;
  let pendingResult = null;
  let timerInterval = null;
  let elapsedSec = 0;

  function showPanel(panel) {
    setupPanel?.classList.toggle("d-none", panel !== "setup");
    roomPanel?.classList.toggle("d-none", panel !== "room");
    resultPanel?.classList.toggle("d-none", panel !== "result");
  }

  function startTimer() {
    window.clearInterval(timerInterval);
    elapsedSec = 0;
    const timerEl = document.getElementById("room-timer");
    const update = () => {
      const m = String(Math.floor(elapsedSec / 60)).padStart(2, "0");
      const s = String(elapsedSec % 60).padStart(2, "0");
      if (timerEl) timerEl.textContent = `${m}:${s}`;
    };
    update();
    timerInterval = window.setInterval(() => {
      elapsedSec += 1;
      update();
    }, 1000);
  }

  function stopTimer() {
    window.clearInterval(timerInterval);
  }

  function renderBullets(container, items) {
    if (!container) return;
    container.innerHTML = "";
    (items || []).forEach((item) => {
      const li = document.createElement("li");
      li.textContent = item;
      container.appendChild(li);
    });
  }

  function renderHistory(history) {
    const list = document.getElementById("turn-history-list");
    if (!list) return;
    list.innerHTML = "";
    if (!history || history.length === 0) {
      const p = document.createElement("p");
      p.className = "empty-note mb-0";
      p.textContent = "Answered questions and scores appear here.";
      list.appendChild(p);
      return;
    }

    history.forEach((entry) => {
      const card = document.createElement("div");
      card.className = "history-turn-card";
      const top = document.createElement("div");
      top.className = "d-flex justify-content-between align-items-center mb-1";
      const label = document.createElement("strong");
      label.className = "small text-white";
      label.textContent = `Q${entry.question.question_order}: ${entry.question.topic}`;
      const score = document.createElement("span");
      score.className = "score-badge";
      score.textContent = `${Math.round(entry.answer.score || 0)}%`;
      top.append(label, score);

      const qText = document.createElement("p");
      qText.className = "small text-secondary mb-0";
      qText.textContent = entry.question.question_text;
      card.append(top, qText);
      list.appendChild(card);
    });
  }

  function renderRoom(state) {
    activeState = state;
    if (state.session.raw_status === "completed" && state.result) {
      renderResult(state);
      return;
    }

    showPanel("room");
    const session = state.session;
    const q = state.current_question;
    document.getElementById("room-session-title").textContent = `${session.title} • ${session.difficulty}`;
    renderHistory(state.history);

    if (state.answered_count > 0) {
      finishEarlyBtn?.classList.remove("d-none");
    } else {
      finishEarlyBtn?.classList.add("d-none");
    }

    if (!q) {
      document.getElementById("room-progress-badge").textContent = "Quick Practice Record";
      document.getElementById("room-topic-badge").textContent = session.category;
      document.getElementById("room-progress-bar").style.width = "0%";
      document.getElementById("current-question-text").textContent =
        "This quick-practice entry does not have AI-generated questions. Start a new AI Interview session to practice step-by-step with Gemini.";
      answerForm?.classList.add("d-none");
      turnFeedbackBox?.classList.add("d-none");
      return;
    }

    const pct = Math.round((q.question_order / session.total_questions) * 100);
    document.getElementById("room-progress-badge").textContent = `Question ${q.question_order} of ${session.total_questions}`;
    document.getElementById("room-topic-badge").textContent = q.topic;
    document.getElementById("room-progress-bar").style.width = `${pct}%`;
    document.getElementById("current-question-text").textContent = q.question_text;

    const followupBadge = document.getElementById("room-followup-badge");
    followupBadge?.classList.toggle("d-none", !q.is_followup);

    answerForm?.classList.remove("d-none");
    turnFeedbackBox?.classList.add("d-none");
    if (answerInput) answerInput.value = "";
    startTimer();
  }

  function renderEvaluation(evalData, isFinal) {
    stopTimer();
    answerForm?.classList.add("d-none");
    turnFeedbackBox?.classList.remove("d-none");

    document.getElementById("eval-score-badge").textContent = `${Math.round(evalData.score || 0)}/100`;
    document.getElementById("eval-ai-feedback").textContent = evalData.ai_feedback || "";
    document.getElementById("eval-ideal-answer").textContent = evalData.ideal_answer || "No model answer generated.";

    const subContainer = document.getElementById("eval-subscores");
    if (subContainer) {
      subContainer.innerHTML = "";
      const labels = [
        ["technical_accuracy", "Technical"],
        ["clarity", "Clarity"],
        ["depth", "Depth"],
        ["structure", "Structure"],
      ];
      labels.forEach(([key, title]) => {
        const col = document.createElement("div");
        col.className = "col-6 col-sm-3";
        const box = document.createElement("div");
        box.className = "subscore-chip";
        const sp = document.createElement("span");
        sp.textContent = title;
        const st = document.createElement("strong");
        st.textContent = `${Math.round((evalData.subscores || {})[key] || 0)}%`;
        box.append(sp, st);
        col.appendChild(box);
        subContainer.appendChild(col);
      });
    }

    renderBullets(document.getElementById("eval-strengths"), evalData.strengths);
    renderBullets(document.getElementById("eval-improvements"), evalData.improvements);

    if (nextQuestionBtn) {
      nextQuestionBtn.textContent = isFinal ? "View Final Scorecard →" : "Proceed to Next Question →";
    }
  }

  function renderResult(state) {
    stopTimer();
    showPanel("result");
    const res = state.result;
    document.getElementById("result-verdict-pill").textContent = res.verdict;
    document.getElementById("result-title").textContent = state.session.title;
    document.getElementById("result-summary").textContent = res.summary_text || "";
    document.getElementById("result-overall-score").innerHTML = `${Math.round(res.overall_score)}<span>/100</span>`;

    const dims = document.getElementById("result-dimension-cards");
    if (dims) {
      dims.innerHTML = "";
      [
        ["Technical Accuracy", res.technical_score],
        ["Communication", res.communication_score],
        ["Problem Solving", res.problem_solving_score],
        ["Structure & Confidence", res.confidence_score],
      ].forEach(([label, val]) => {
        const col = document.createElement("div");
        col.className = "col-6 col-md-3";
        const chip = document.createElement("div");
        chip.className = "subscore-chip h-100";
        const sp = document.createElement("span");
        sp.textContent = label;
        const st = document.createElement("strong");
        st.textContent = `${Math.round(val)}%`;
        chip.append(sp, st);
        col.appendChild(chip);
        dims.appendChild(col);
      });
    }

    renderBullets(document.getElementById("result-strengths"), res.strengths);
    renderBullets(document.getElementById("result-weaknesses"), res.weaknesses);
    renderBullets(document.getElementById("result-recommendations"), res.recommendations);

    const qaContainer = document.getElementById("result-qa-review");
    if (qaContainer) {
      qaContainer.innerHTML = "";
      (state.history || []).forEach((item) => {
        const box = document.createElement("div");
        box.className = "feedback-subcard";
        const head = document.createElement("div");
        head.className = "d-flex justify-content-between align-items-center mb-2";
        const title = document.createElement("strong");
        title.className = "text-white";
        title.textContent = `Q${item.question.question_order}: ${item.question.question_text}`;
        const badge = document.createElement("span");
        badge.className = "score-badge ms-2 flex-shrink-0";
        badge.textContent = `${Math.round(item.answer.score || 0)}%`;
        head.append(title, badge);

        const ans = document.createElement("p");
        ans.className = "small text-secondary mb-2";
        ans.textContent = `Your Answer: ${item.answer.answer_text}`;

        const fb = document.createElement("p");
        fb.className = "small text-info mb-0";
        fb.textContent = `AI Feedback: ${item.answer.ai_feedback || ""}`;

        box.append(head, ans, fb);
        qaContainer.appendChild(box);
      });
    }
  }

  // Optional Web Speech API microphone dictation
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SpeechRecognition && voiceBtn) {
    voiceBtn.classList.remove("d-none");
    let recognition = null;
    let listening = false;
    voiceBtn.addEventListener("click", () => {
      if (listening && recognition) {
        recognition.stop();
        return;
      }
      recognition = new SpeechRecognition();
      recognition.lang = "en-US";
      recognition.continuous = true;
      recognition.interimResults = false;
      recognition.onstart = () => {
        listening = true;
        voiceBtn.textContent = "Stop Voice";
      };
      recognition.onend = () => {
        listening = false;
        voiceBtn.textContent = "Voice Input";
      };
      recognition.onresult = (event) => {
        const transcript = Array.from(event.results)
          .slice(event.resultIndex)
          .map((r) => r[0].transcript)
          .join(" ");
        if (answerInput) {
          answerInput.value = `${answerInput.value} ${transcript}`.trim();
        }
      };
      recognition.start();
    });
  }

  // Check Gemini API readiness without exposing keys
  try {
    const status = await window.InterviewIQ.request("/api/interviews/status");
    if (status.gemini_configured) {
      if (statusBadge) statusBadge.textContent = `AI Ready • ${status.model}`;
      configAlert?.classList.add("d-none");
    } else {
      if (statusBadge) statusBadge.textContent = "AI Key Missing";
      if (configMsg) configMsg.textContent = status.message;
      configAlert?.classList.remove("d-none");
      if (startBtn) startBtn.disabled = true;
    }
  } catch (err) {
    if (err.status === 401) {
      window.location.replace("/login");
      return;
    }
    if (statusBadge) statusBadge.textContent = "Status Unavailable";
  }

  if (initialSessionId) {
    try {
      const state = await window.InterviewIQ.request(`/api/interviews/${initialSessionId}`);
      renderRoom(state);
    } catch (err) {
      window.InterviewIQ.showToast(err.message || "Could not load interview session.", true);
      showPanel("setup");
    }
  } else {
    showPanel("setup");
  }

  setupForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!startBtn) return;
    startBtn.disabled = true;
    const orig = startBtn.textContent;
    startBtn.textContent = "Generating Question 1...";

    try {
      const state = await window.InterviewIQ.request("/api/interviews/start", {
        method: "POST",
        body: JSON.stringify({
          interview_type: document.getElementById("setup-type").value,
          category: document.getElementById("setup-category").value,
          difficulty: document.getElementById("setup-difficulty").value,
          total_questions: Number(document.getElementById("setup-questions").value),
          focus_topic: document.getElementById("setup-topic").value.trim(),
        }),
      });
      window.history.replaceState({}, "", `/interview/${state.session.id}`);
      renderRoom(state);
    } catch (err) {
      if (err.status === 503) {
        if (configMsg) configMsg.textContent = err.message;
        configAlert?.classList.remove("d-none");
      }
      window.InterviewIQ.showToast(err.message || "Unable to start AI interview.", true);
    } finally {
      startBtn.disabled = false;
      startBtn.textContent = orig;
    }
  });

  answerForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!activeState || !activeState.current_question) return;
    const answerText = answerInput?.value.trim() || "";
    if (answerText.length < 10) {
      window.InterviewIQ.showToast("Please write at least 10 characters before submitting.", true);
      return;
    }

    submitAnswerBtn.disabled = true;
    const orig = submitAnswerBtn.textContent;
    submitAnswerBtn.textContent = "Evaluating with Gemini...";

    try {
      const res = await window.InterviewIQ.request(
        `/api/interviews/${activeState.session.id}/answer`,
        {
          method: "POST",
          body: JSON.stringify({
            question_id: activeState.current_question.id,
            answer_text: answerText,
            time_taken_sec: elapsedSec,
          }),
        }
      );
      activeState = res.state;
      pendingNextQuestion = res.next_question;
      pendingResult = res.result;
      renderHistory(res.state.history);
      renderEvaluation(res.evaluation, Boolean(res.is_final_question));
    } catch (err) {
      window.InterviewIQ.showToast(err.message || "Evaluation failed.", true);
    } finally {
      submitAnswerBtn.disabled = false;
      submitAnswerBtn.textContent = orig;
    }
  });

  nextQuestionBtn?.addEventListener("click", () => {
    if (pendingResult) {
      renderResult(activeState);
      return;
    }
    if (activeState && pendingNextQuestion) {
      renderRoom(activeState);
    }
  });

  finishEarlyBtn?.addEventListener("click", async () => {
    if (!activeState) return;
    finishEarlyBtn.disabled = true;
    try {
      const res = await window.InterviewIQ.request(
        `/api/interviews/${activeState.session.id}/complete`,
        { method: "POST", body: "{}" }
      );
      renderResult(res.state);
    } catch (err) {
      window.InterviewIQ.showToast(err.message || "Could not finalize session.", true);
    } finally {
      finishEarlyBtn.disabled = false;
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
