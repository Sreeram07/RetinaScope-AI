"use strict";

const auth = (id) => document.getElementById(id);

const authScreen = auth("authScreen");
const appShell = auth("appShell");

function showAuthView(view) {
  auth("loginView").hidden = view !== "login";
  auth("registerView").hidden = view !== "register";

  auth("loginError").textContent = "";
  auth("registerError").textContent = "";
}

function showApplication(user) {
  if (user.role === "admin") {
    window.location.href = "/admin";
    return;
  }

  authScreen.hidden = true;
  appShell.hidden = false;
  auth("customerName").textContent = user.name || user.email || "Customer";
  window.dispatchEvent(new Event("customer-app-ready"));
}

function showAuthentication() {
  appShell.hidden = true;
  authScreen.hidden = false;
  showAuthView("login");
}

async function authRequest(url, data) {
  const response = await fetch(url, {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(data)
  });

  const result = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(result.detail || "Something went wrong. Please try again.");
  }

  return result;
}

// Switch between login and registration
document.querySelectorAll("[data-auth-view]").forEach((button) => {
  button.addEventListener("click", () => {
    showAuthView(button.dataset.authView);
  });
});

// Show or hide password
document.querySelectorAll("[data-password]").forEach((button) => {
  button.addEventListener("click", () => {
    const field = auth(button.dataset.password);
    const visible = field.type === "text";

    field.type = visible ? "password" : "text";
    button.textContent = visible ? "Show" : "Hide";
  });
});

// Customer login
auth("loginForm").addEventListener("submit", async (event) => {
  event.preventDefault();

  const button = auth("loginSubmit");
  const error = auth("loginError");

  error.textContent = "";
  button.disabled = true;
  button.querySelector("span:first-child").textContent = "Signing in...";

  try {
    await authRequest("/api/login", {
      email: auth("loginEmail").value.trim(),
      password: auth("loginPassword").value
    });

    const response = await fetch("/api/me", {
      credentials: "same-origin"
    });

    if (!response.ok) {
      throw new Error("Login succeeded, but your session could not be verified.");
    }

    const user = await response.json();
    showApplication(user);

  } catch (err) {
    error.textContent = err.message;
  } finally {
    button.disabled = false;
    button.querySelector("span:first-child").textContent = "Sign in";
  }
});

// Customer registration
auth("registerForm").addEventListener("submit", async (event) => {
  event.preventDefault();

  const button = auth("registerSubmit");
  const error = auth("registerError");

  error.textContent = "";
  button.disabled = true;
  button.querySelector("span:first-child").textContent = "Creating account...";

  try {
    const name = auth("registerName").value.trim();
    const email = auth("registerEmail").value.trim();
    const password = auth("registerPassword").value;

    await authRequest("/api/register", {
      name,
      email,
      password
    });

    auth("loginEmail").value = email;
    auth("loginPassword").value = "";
    showAuthView("login");

    auth("loginError").textContent =
      "Account created successfully! Please sign in.";

  } catch (err) {
    error.textContent = err.message;
  } finally {
    button.disabled = false;
    button.querySelector("span:first-child").textContent = "Create account";
  }
});

// Customer logout
auth("logoutBtn").addEventListener("click", async () => {
  try {
    await fetch("/api/logout", {
      method: "POST",
      credentials: "same-origin"
    });
  } finally {
    showAuthentication();
  }
});

// Theme toggle on authentication page
auth("authThemeBtn").addEventListener("click", () => {
  const current = document.documentElement.dataset.theme || "dark";
  const next = current === "dark" ? "light" : "dark";

  document.documentElement.dataset.theme = next;

  try {
    localStorage.setItem("theme", next);
  } catch (err) {}
});

// Check existing login session when the page opens
(async function initializeAuthentication() {
  showAuthentication();

  try {
    const response = await fetch("/api/me", {
      credentials: "same-origin"
    });

    if (!response.ok) return;

    const user = await response.json();
    showApplication(user);

  } catch (err) {
    showAuthentication();
  }
})();