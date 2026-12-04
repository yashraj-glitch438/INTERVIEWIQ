/**
 * Shared client utilities for INTERVIEWIQ API requests and notifications.
 */
window.InterviewIQ = {
  async request(url, options = {}) {
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content");
    const method = (options.method || "GET").toUpperCase();
    const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData;
    const headers = {
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...(options.headers || {}),
    };
    if (csrfToken && !["GET", "HEAD", "OPTIONS", "TRACE"].includes(method)) {
      headers["X-CSRFToken"] = csrfToken;
    }

    const config = {
      credentials: "same-origin",
      ...options,
      headers,
    };

    const response = await fetch(url, config);
    const contentType = response.headers.get("Content-Type") || "";
    const data = contentType.includes("application/json")
      ? await response.json()
      : {};

    if (!response.ok) {
      const error = new Error(data.error || "Request failed");
      error.status = response.status;
      error.data = data;
      throw error;
    }
    return data;
  },

  showToast(message, isError = false) {
    let toast = document.getElementById("iiq-toast");
    if (!toast) {
      toast = document.createElement("div");
      toast.id = "iiq-toast";
      toast.className = "iiq-toast";
      toast.setAttribute("role", "status");
      toast.setAttribute("aria-live", "polite");
      document.body.appendChild(toast);
    }

    toast.textContent = message;
    toast.classList.toggle("error", Boolean(isError));
    toast.classList.add("visible");

    window.clearTimeout(this._toastTimer);
    this._toastTimer = window.setTimeout(() => {
      toast.classList.remove("visible");
    }, 3400);
  },

  getInitials(name) {
    if (!name) return "IQ";
    const parts = name.trim().split(/\s+/);
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  },
};
