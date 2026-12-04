/**
 * INTERVIEWIQ Profile & Security Settings controller.
 */
document.addEventListener("DOMContentLoaded", () => {
  const profileForm = document.getElementById("profile-form");
  const passwordForm = document.getElementById("password-form");
  const logoutBtn = document.getElementById("logout-btn");
  const avatarEl = document.getElementById("profile-avatar");
  const sidebarNameEl = document.getElementById("profile-sidebar-name");
  const sidebarRoleEl = document.getElementById("profile-sidebar-role");

  if (avatarEl && sidebarNameEl) {
    avatarEl.textContent = window.InterviewIQ.getInitials(sidebarNameEl.textContent);
  }

  profileForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const saveBtn = document.getElementById("save-profile-btn");
    const fullName = document.getElementById("prof-name").value.trim();
    const targetRole = document.getElementById("prof-role").value;
    const experienceLevel = document.getElementById("prof-level").value;
    const university = document.getElementById("prof-university").value.trim();

    if (fullName.length < 2) {
      window.InterviewIQ.showToast("Full name must be at least 2 characters.", true);
      return;
    }

    saveBtn.disabled = true;
    try {
      const res = await window.InterviewIQ.request("/api/auth/profile", {
        method: "PATCH",
        body: JSON.stringify({
          full_name: fullName,
          target_role: targetRole,
          experience_level: experienceLevel,
          university,
        }),
      });
      if (sidebarNameEl) sidebarNameEl.textContent = res.user.full_name;
      if (sidebarRoleEl) sidebarRoleEl.textContent = res.user.target_role;
      if (avatarEl) avatarEl.textContent = window.InterviewIQ.getInitials(res.user.full_name);
      window.InterviewIQ.showToast("Profile updated successfully.");
    } catch (err) {
      window.InterviewIQ.showToast(err.message || "Could not update profile.", true);
    } finally {
      saveBtn.disabled = false;
    }
  });

  passwordForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const saveBtn = document.getElementById("save-password-btn");
    const currentPassword = document.getElementById("pw-current").value;
    const newPassword = document.getElementById("pw-new").value;
    const confirmPassword = document.getElementById("pw-confirm").value;

    if (newPassword !== confirmPassword) {
      window.InterviewIQ.showToast("New passwords do not match.", true);
      return;
    }

    saveBtn.disabled = true;
    try {
      await window.InterviewIQ.request("/api/auth/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
          confirm_password: confirmPassword,
        }),
      });
      passwordForm.reset();
      window.InterviewIQ.showToast("Password updated securely.");
    } catch (err) {
      window.InterviewIQ.showToast(err.message || "Could not update password.", true);
    } finally {
      saveBtn.disabled = false;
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
