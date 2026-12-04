/**
 * INTERVIEWIQ Landing Page interactivity:
 * - Sticky header shadow on scroll
 * - Auto-close Bootstrap mobile collapse when a nav link is clicked
 * - Interactive role track preview widget
 */
document.addEventListener("DOMContentLoaded", () => {
  const header = document.getElementById("site-header");
  const navbarCollapse = document.getElementById("landingNavbar");

  window.addEventListener("scroll", () => {
    if (!header) return;
    header.classList.toggle("scrolled", window.scrollY > 12);
  });

  if (navbarCollapse && window.bootstrap) {
    navbarCollapse.querySelectorAll("a.nav-link").forEach((link) => {
      link.addEventListener("click", () => {
        if (navbarCollapse.classList.contains("show")) {
          const instance = window.bootstrap.Collapse.getOrCreateInstance(navbarCollapse);
          instance.hide();
        }
      });
    });
  }

  const trackData = {
    swe: {
      title: "Full-Stack Software Engineer Track",
      score: 88,
      delta: "+11 pts over last 7 days",
      bars: [
        { label: "Algorithms & Complexity", value: 90 },
        { label: "System Architecture", value: 84 },
        { label: "Structured Communication", value: 89 },
      ],
      tip: "Strong edge-case analysis on hash map lookups. Clarify space complexity tradeoffs before coding.",
    },
    data: {
      title: "Data Science & ML Engineer Track",
      score: 84,
      delta: "+9 pts over last 7 days",
      bars: [
        { label: "SQL & Data Modeling", value: 88 },
        { label: "ML System Tradeoffs", value: 81 },
        { label: "Experiment Metrics", value: 83 },
      ],
      tip: "Clear feature-engineering rationale. Quantify precision-recall impact under class imbalance.",
    },
    pm: {
      title: "Behavioral & Leadership Track",
      score: 91,
      delta: "+14 pts over last 7 days",
      bars: [
        { label: "STAR Story Clarity", value: 94 },
        { label: "Ownership & Conflict", value: 89 },
        { label: "Concise Pacing", value: 90 },
      ],
      tip: "Great ownership framing. Keep situation context under 20 seconds so action steps shine.",
    },
  };

  const tabs = document.querySelectorAll(".track-tab");
  const roleTitle = document.getElementById("preview-role-title");
  const scoreValue = document.getElementById("preview-score-value");
  const deltaEl = document.getElementById("preview-delta");
  const ring = document.getElementById("preview-ring");
  const ringLabel = document.getElementById("preview-ring-label");
  const barsContainer = document.getElementById("preview-bars");
  const tipText = document.getElementById("preview-tip-text");

  const circumference = 2 * Math.PI * 34;

  function renderTrack(key) {
    const info = trackData[key];
    if (!info) return;

    if (roleTitle) roleTitle.textContent = info.title;
    if (scoreValue) scoreValue.textContent = String(info.score);
    if (deltaEl) deltaEl.textContent = info.delta;
    if (ringLabel) ringLabel.textContent = `${info.score}%`;
    if (ring) {
      const offset = circumference - (info.score / 100) * circumference;
      ring.style.strokeDashoffset = String(offset.toFixed(1));
    }
    if (tipText) tipText.textContent = info.tip;

    if (barsContainer) {
      barsContainer.innerHTML = info.bars
        .map(
          (b) => `
          <div class="bar-row">
            <div class="bar-label"><span>${b.label}</span><strong>${b.value}%</strong></div>
            <div class="bar-track"><div class="bar-fill" style="width: ${b.value}%"></div></div>
          </div>`
        )
        .join("");
    }
  }

  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      tabs.forEach((t) => {
        t.classList.remove("active");
        t.setAttribute("aria-selected", "false");
      });
      tab.classList.add("active");
      tab.setAttribute("aria-selected", "true");
      renderTrack(tab.dataset.track);
    });
  });

  renderTrack("swe");
});
