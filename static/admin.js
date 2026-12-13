
"use strict";

const $ = (id) => document.getElementById(id);

let allScans = [];

async function api(url, options = {}) {
    const response = await fetch(url, {
        credentials: "same-origin",
        ...options
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(data.detail || "Request failed");
    }

    return data;
}

function showError(message) {
    $("dashboardError").textContent = message;
}

function dateText(value) {
    if (!value) return "-";

    const date = new Date(value);

    return Number.isNaN(date.getTime())
        ? "-"
        : date.toLocaleString();
}

function safe(value) {
    const span = document.createElement("span");
    span.textContent = value ?? "-";
    return span.innerHTML;
}

function addRow(tbody, values) {
    const tr = document.createElement("tr");

    values.forEach(value => {
        const td = document.createElement("td");

        if (value instanceof Node) {
            td.appendChild(value);
        } else {
            td.textContent = value ?? "-";
        }

        tr.appendChild(td);
    });

    tbody.appendChild(tr);
}

function button(label, action) {
    const btn = document.createElement("button");
    btn.className = "action-button";
    btn.textContent = label;
    btn.addEventListener("click", action);
    return btn;
}

// -------------------------------
// LOGIN
// -------------------------------

$("adminLoginForm").addEventListener("submit", async event => {
    event.preventDefault();

    $("loginError").textContent = "";
    $("loginButton").disabled = true;
    $("loginButton").textContent = "Signing in...";

    try {
        await api("/api/admin/login", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                email: $("adminEmail").value.trim(),
                password: $("adminPassword").value
            })
        });

        await initializeDashboard();

    } catch (error) {
        $("loginError").textContent = error.message;
    } finally {
        $("loginButton").disabled = false;
        $("loginButton").textContent = "Sign in";
    }
});

// -------------------------------
// AUTHENTICATION CHECK
// -------------------------------

async function initializeDashboard() {
    const user = await api("/api/me");

    if (user.role !== "admin") {
        throw new Error("Administrator access required");
    }

    $("adminIdentity").textContent =
        user.name + " · " + user.email;

    $("loginScreen").hidden = true;
    $("dashboard").hidden = false;

    await loadOverview();
}

// -------------------------------
// NAVIGATION
// -------------------------------

document.querySelectorAll(".nav-item").forEach(btn => {
    btn.addEventListener("click", async () => {
        const section = btn.dataset.section;

        document.querySelectorAll(".nav-item").forEach(item => {
            item.classList.toggle("active", item === btn);
        });

        document.querySelectorAll(".section").forEach(item => {
            item.hidden = true;
        });

        $(section + "Section").hidden = false;

        $("pageTitle").textContent = {
            overview: "Overview",
            users: "User Management",
            scans: "Scan Monitoring",
            activities: "Activity Logs"
        }[section];

        try {
            showError("");

            if (section === "overview") await loadOverview();
            if (section === "users") await loadUsers();
            if (section === "scans") await loadScans();
            if (section === "activities") await loadActivities();

        } catch (error) {
            showError(error.message);
        }
    });
});

// -------------------------------
// OVERVIEW
// -------------------------------

async function loadOverview() {
    const data = await api("/api/admin/stats");

    $("totalUsers").textContent = data.total_users;
    $("activeUsers").textContent = data.active_users;
    $("totalScans").textContent = data.total_scans;
    $("todayScans").textContent = data.today_scans;

    const distribution = $("gradeDistribution");
    distribution.replaceChildren();

    (data.distribution || []).forEach((count, grade) => {
        const row = document.createElement("div");
        row.className = "grade-row";

        const label = document.createElement("span");
        label.textContent = "Grade " + grade;

        const bar = document.createElement("div");
        bar.className = "bar";

        const fill = document.createElement("div");
        fill.className = "bar-fill";
        fill.style.width = (
            data.total_scans
                ? count / data.total_scans * 100
                : 0
        ) + "%";

        bar.appendChild(fill);

        const number = document.createElement("strong");
        number.textContent = count;

        row.append(label, bar, number);
        distribution.appendChild(row);
    });
}

// -------------------------------
// USERS
// -------------------------------

async function loadUsers() {
    const users = await api("/api/admin/users");
    const tbody = $("usersTable");

    tbody.replaceChildren();

    users.forEach(user => {
        const status = document.createElement("span");
        status.className = "status" +
            (user.is_active ? "" : " inactive");

        status.textContent =
            user.is_active ? "Active" : "Inactive";

        const action = button(
            user.is_active ? "Deactivate" : "Activate",
            async () => {
                try {
                    await api(
                        `/api/admin/users/${user.id}/status?is_active=${!user.is_active}`,
                        { method: "PATCH" }
                    );

                    await loadUsers();

                } catch (error) {
                    showError(error.message);
                }
            }
        );

        addRow(tbody, [
            user.name,
            user.email,
            dateText(user.created_at),
            user.scan_count,
            status,
            action
        ]);
    });
}

// -------------------------------
// SCANS
// -------------------------------

async function loadScans(query = "") {
    allScans = await api(
        "/api/admin/records?q=" + encodeURIComponent(query)
    );

    const tbody = $("scansTable");
    tbody.replaceChildren();

    allScans.forEach(scan => {
        const report = button("View PDF", () => {
            window.open(
                `/api/records/${encodeURIComponent(scan.id)}/report.pdf`,
                "_blank"
            );
        });

        addRow(tbody, [
            scan.patient_name || "-",
            scan.customer_name || "-",
            `${scan.grade}: ${scan.label}`,
            `${(scan.confidence * 100).toFixed(1)}%`,
            scan.mode,
            dateText(scan.created_at),
            report
        ]);
    });
}

let searchTimer;

$("scanSearch").addEventListener("input", event => {
    clearTimeout(searchTimer);

    searchTimer = setTimeout(async () => {
        try {
            await loadScans(event.target.value);
        } catch (error) {
            showError(error.message);
        }
    }, 300);
});

// -------------------------------
// ACTIVITY LOGS
// -------------------------------

async function loadActivities() {
    const activities = await api("/api/admin/activities");
    const tbody = $("activitiesTable");

    tbody.replaceChildren();

    activities.forEach(item => {
        addRow(tbody, [
            item.user_name,
            item.user_email,
            item.role,
            item.action,
            JSON.stringify(item.details),
            dateText(item.created_at)
        ]);
    });
}

// -------------------------------
// REFRESH BUTTONS
// -------------------------------

document.querySelectorAll("[data-refresh]").forEach(btn => {
    btn.addEventListener("click", async () => {
        try {
            showError("");

            const section = btn.dataset.refresh;

            if (section === "users") await loadUsers();
            if (section === "scans") await loadScans($("scanSearch").value);
            if (section === "activities") await loadActivities();

        } catch (error) {
            showError(error.message);
        }
    });
});

// -------------------------------
// LOGOUT
// -------------------------------

$("logoutButton").addEventListener("click", async () => {
    try {
        await api("/api/logout", { method: "POST" });
    } finally {
        window.location.href = "/admin";
    }
});

// -------------------------------
// PAGE INITIALIZATION
// -------------------------------

(async function start() {
    try {
        await initializeDashboard();
    } catch (error) {
        $("dashboard").hidden = true;
        $("loginScreen").hidden = false;

        if (error.message !== "Please log in first" &&
            error.message !== "Invalid or expired login session") {
            $("loginError").textContent = error.message;
        }
    }
})();
