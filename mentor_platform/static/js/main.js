// Client-side behaviour: validation, auto-submit, confirmations, progress bars.
document.addEventListener("DOMContentLoaded", () => {
  // Fill progress bars
  document.querySelectorAll(".bar").forEach(bar => {
    const pct = bar.dataset.pct || 0;
    requestAnimationFrame(() => (bar.firstElementChild.style.width = pct + "%"));
  });

  // Form validation for login/register
  document.querySelectorAll("form[data-validate]").forEach(form => {
    form.addEventListener("submit", e => {
      const msg = form.querySelector(".error-text");
      const email = form.email.value.trim();
      const pw = form.password.value;
      let err = "";
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) err = "Enter a valid email address.";
      else if (form.name && form.name.value !== undefined && form.querySelector("[minlength]") && pw.length < 6)
        err = "Password must be at least 6 characters.";
      if (err) { e.preventDefault(); msg.textContent = err; msg.hidden = false; }
    });
  });

  // Task status changes save immediately
  document.querySelectorAll("[data-autosubmit]").forEach(sel =>
    sel.addEventListener("change", () => sel.form.submit()));

  // Confirm destructive actions
  document.querySelectorAll("form[data-confirm]").forEach(f =>
    f.addEventListener("submit", e => { if (!confirm(f.dataset.confirm)) e.preventDefault(); }));

  // Dismiss flash messages after a few seconds
  document.querySelectorAll(".flash.ok").forEach(el => setTimeout(() => el.remove(), 4000));
});
