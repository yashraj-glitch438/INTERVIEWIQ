/**
 * INTERVIEWIQ Registration Page controller.
 */
document.addEventListener("DOMContentLoaded", async () => {
  const form = document.getElementById("register-form");
  const nameInput = document.getElementById("reg-name");
  const universityInput = document.getElementById("reg-university");
  const emailInput = document.getElementById("reg-email");
  const roleSelect = document.getElementById("reg-role");
  const levelSelect = document.getElementById("reg-level");
  const passwordInput = document.getElementById("reg-password");
  const confirmInput = document.getElementById("reg-confirm");
  const toggleBtn = document.getElementById("toggle-reg-password");
  const submitBtn = document.getElementById("register-submit-btn");
  const alertBox = document.getElementById("register-alert");
  const strengthBars = document.querySelectorAll("#strength-bars .strength-bar");
  const strengthText = document.getElementById("strength-text");

  // If already authenticated, proceed directly to dashboard
  try {
    await window.InterviewIQ.request("/api/me");
    window.location.replace("/dashboard");
    return;
  } catch {
    // Remain on registration page
  }

  function showError(message) {
    if (!alertBox) return;
    alertBox.textContent = message;
    alertBox.classList.add("visible");
  }

  function clearError() {
    if (!alertBox) return;
    alertBox.textContent = "";
    alertBox.classList.remove("visible");
  }

  function evaluateStrength(pw) {
    let score = 0;
    if (pw.length >= 8) score += 1;
    if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) score += 1;
    if (/\d/.test(pw)) score += 1;
    if (/[^A-Za-z0-9]/.test(pw)) score += 1;
    return score;
  }

  if (passwordInput) {
    passwordInput.addEventListener("input", () => {
      const pw = passwordInput.value;
      const score = evaluateStrength(pw);
      const labels = [
        "Use 8+ chars with uppercase, numbers, or symbols",
        "Weak — add uppercase letters or numbers",
        "Fair — add a symbol for stronger security",
        "Good — strong student password",
        "Excellent — very strong password",
      ];

      strengthBars.forEach((bar, idx) => {
        bar.classList.toggle("active", idx < score);
        bar.classList.toggle("strong", score >= 3 && idx < score);
      });

      if (strengthText) {
        strengthText.textContent = pw.length === 0 ? labels[0] : labels[score];
      }
    });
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

  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearError();

      const fullName = nameInput.value.trim();
      const university = universityInput.value.trim();
      const email = emailInput.value.trim();
      const targetRole = roleSelect.value;
      const experienceLevel = levelSelect.value;
      const password = passwordInput.value;
      const confirmPassword = confirmInput.value;

      if (fullName.length < 2) {
        showError("Please enter your full name (at least 2 characters).");
        nameInput.focus();
        return;
      }

      if (!email || !email.includes("@")) {
        showError("Please enter a valid email address.");
        emailInput.focus();
        return;
      }

      if (password.length < 8) {
        showError("Password must be at least 8 characters long.");
        passwordInput.focus();
        return;
      }

      if (password !== confirmPassword) {
        showError("Passwords do not match. Please re-enter them.");
        confirmInput.focus();
        return;
      }

      submitBtn.disabled = true;
      const originalText = submitBtn.textContent;
      submitBtn.textContent = "Creating account...";

      try {
        const result = await window.InterviewIQ.request("/api/auth/register", {
          method: "POST",
          body: JSON.stringify({
            full_name: fullName,
            university,
            email,
            target_role: targetRole,
            experience_level: experienceLevel,
            password,
            confirm_password: confirmPassword,
          }),
        });
        window.location.href = result.redirect || "/dashboard";
      } catch (err) {
        showError(err.message || "Registration failed. Please try again.");
        submitBtn.disabled = false;
        submitBtn.textContent = originalText;
      }
    });
  }
});
