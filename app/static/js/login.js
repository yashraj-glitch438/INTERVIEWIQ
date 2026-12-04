/**
 * INTERVIEWIQ Login Page controller.
 */
document.addEventListener("DOMContentLoaded", async () => {
  const form = document.getElementById("login-form");
  const emailInput = document.getElementById("login-email");
  const passwordInput = document.getElementById("login-password");
  const rememberInput = document.getElementById("remember-me");
  const toggleBtn = document.getElementById("toggle-login-password");
  const submitBtn = document.getElementById("login-submit-btn");
  const demoBtn = document.getElementById("demo-login-btn");
  const alertBox = document.getElementById("login-alert");

  // If already signed in, redirect straight to student dashboard
  try {
    await window.InterviewIQ.request("/api/me");
    window.location.replace("/dashboard");
    return;
  } catch {
    // Not signed in yet; remain on login page
  }

  function showError(msg) {
    if (!alertBox) return;
    alertBox.textContent = msg;
    alertBox.classList.add("visible");
  }

  function clearError() {
    if (!alertBox) return;
    alertBox.textContent = "";
    alertBox.classList.remove("visible");
  }

  if (toggleBtn && passwordInput) {
    toggleBtn.addEventListener("click", () => {
      const nextType = passwordInput.type === "password" ? "text" : "password";
      passwordInput.type = nextType;
      toggleBtn.setAttribute(
        "aria-label",
        nextType === "password" ? "Show password" : "Hide password"
      );
    });
  }

  async function submitCredentials(email, password, rememberMe) {
    clearError();
    submitBtn.disabled = true;
    const originalText = submitBtn.textContent;
    submitBtn.textContent = "Signing in...";

    try {
      const result = await window.InterviewIQ.request("/api/login", {
        method: "POST",
        body: JSON.stringify({
          email,
          password,
          remember_me: rememberMe,
        }),
      });
      window.location.href = result.redirect || "/dashboard";
    } catch (err) {
      showError(err.message || "Unable to sign in. Please check your credentials.");
      submitBtn.disabled = false;
      submitBtn.textContent = originalText;
    }
  }

  if (form) {
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const email = emailInput.value.trim();
      const password = passwordInput.value;

      if (!email || !email.includes("@")) {
        showError("Please enter a valid student email address.");
        emailInput.focus();
        return;
      }
      if (!password) {
        showError("Please enter your password.");
        passwordInput.focus();
        return;
      }

      submitCredentials(email, password, Boolean(rememberInput?.checked));
    });
  }

  if (demoBtn) {
    demoBtn.addEventListener("click", async () => {
      clearError();
      demoBtn.disabled = true;
      const originalText = demoBtn.textContent;
      demoBtn.textContent = "Signing into demo...";

      try {
        const result = await window.InterviewIQ.request("/api/demo-login", {
          method: "POST",
          body: JSON.stringify({}),
        });
        window.location.href = result.redirect || "/dashboard";
      } catch (err) {
        showError(err.message || "Demo account is not configured yet.");
        demoBtn.disabled = false;
        demoBtn.textContent = originalText;
      }
    });
  }
});
