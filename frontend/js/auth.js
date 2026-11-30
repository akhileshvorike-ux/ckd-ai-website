let csrfToken = "";
async function initializeAuth() {
  const response = await fetch("/csrf-token");
  if (!response.ok) throw new Error("Unable to initialize secure session.");
  const data = await response.json();
  csrfToken = data.csrf_token;
}
function showMessage(message, success = false) {
  const element = document.getElementById("authMessage");
  if (element) {
    element.textContent = message;
    element.className = success ? "auth-message success" : "auth-message error";
  }
}
const loginForm = document.getElementById("loginForm");
if (loginForm) {
  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = document.getElementById("loginButton");
    try {
      button.disabled = true;
      button.textContent = "Signing in…";
      await initializeAuth();
      const response = await fetch("/login", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
        body: JSON.stringify({
          email: document.getElementById("email").value.trim(),
          password: document.getElementById("password").value,
          portal: loginForm.dataset.portal || "patient"
    })
      });
      const data = await response.json();
      if (!response.ok || data.status !== "success") throw new Error(data.message || "Login failed.");
      window.location.href = data.redirect || "/dashboard.html";
    } catch (error) {
      showMessage(error.message);
      button.disabled = false;
      button.textContent = "Sign in securely →";
    }
  });
}
const registerForm = document.getElementById("registerForm");
if (registerForm) {
  registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = document.getElementById("registerButton");
    const name = document.getElementById("name").value.trim();
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;
    const confirmPassword = document.getElementById("confirmPassword").value;
    if (password !== confirmPassword) { showMessage("Passwords do not match."); return; }
    if (password.length < 10) { showMessage("Password must contain at least 10 characters."); return; }
    try {
      button.disabled = true;
      button.textContent = "Creating account…";
      await initializeAuth();
      const portal = registerForm.dataset.portal || "patient";

const registrationUrl = portal === "doctor"
  ? "/doctor/register"
  : "/register";

const response = await fetch(registrationUrl, {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken
  },
  body: JSON.stringify({ name, email, password })
});
      const data = await response.json();
      if (!response.ok || data.status !== "success") throw new Error(data.message || "Registration failed.");
      showMessage(data.message || "Account created. Please sign in.", true);
      setTimeout(() => {
        window.location.href = portal === "doctor"
        ? "/doctor-login.html"
        : "/login.html";
      }, 1000);
    } catch (error) {
      showMessage(error.message);
      button.disabled = false;
      button.textContent = "Create patient account →";
    }
  });
}
