/**
 * Shared REST API Client, Authentication Guard, Sidebar Shell, and UI Utilities
 * Communicates strictly with the local Flask backend via JSON + session cookies.
 */

const FinanceAPI = (() => {
    const defaultBase = window.location.protocol === "file:"
        ? "http://127.0.0.1:5000/api"
        : `${window.location.protocol}//${window.location.hostname || "127.0.0.1"}:5000/api`;

    const API_BASE = window.FINANCE_API_BASE || defaultBase;

    const state = {
        user: null,
        preferences: null,
        currencySymbol: "₹",
    };

    function getToastContainer() {
        let container = document.getElementById("toast-stack");
        if (!container) {
            container = document.createElement("div");
            container.id = "toast-stack";
            container.className = "toast-stack";
            document.body.appendChild(container);
        }
        return container;
    }

    function showToast(message, type = "info") {
        const container = getToastContainer();
        const toast = document.createElement("div");
        toast.className = `fintech-toast toast-${type}`;
        const iconMap = {
            success: "bi-check-circle-fill text-success",
            error: "bi-exclamation-triangle-fill text-danger",
            warning: "bi-exclamation-circle-fill text-warning",
            info: "bi-info-circle-fill text-primary",
        };
        toast.innerHTML = `<i class="bi ${iconMap[type] || iconMap.info}"></i><span>${escapeHtml(message)}</span>`;
        container.appendChild(toast);
        setTimeout(() => toast.remove(), 4200);
    }

    function escapeHtml(text) {
        if (text === null || text === undefined) return "";
        return String(text)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    function formatCurrency(amount, symbolOverride) {
        const sym = symbolOverride || state.currencySymbol || "₹";
        const num = Number(amount || 0);
        const absFormatted = Math.abs(num).toLocaleString("en-IN", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
        });
        return num < 0 ? `-${sym}${absFormatted}` : `${sym}${absFormatted}`;
    }

    function currentMonthStr() {
        const now = new Date();
        return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
    }

    function todayStr() {
        const now = new Date();
        return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
    }

    async function request(endpoint, options = {}, { redirectOn401 = true } = {}) {
        const fetchOptions = {
            method: options.method || "GET",
            credentials: "include",
            headers: {
                "Content-Type": "application/json",
                ...(options.headers || {}),
            },
        };
        if (options.body !== undefined) {
            fetchOptions.body = typeof options.body === "string"
                ? options.body
                : JSON.stringify(options.body);
        }

        let response;
        try {
            response = await fetch(`${API_BASE}${endpoint}`, fetchOptions);
        } catch (err) {
            throw new Error("Cannot reach backend API server. Ensure Flask is running on port 5000.");
        }

        let payload = null;
        try {
            payload = await response.json();
        } catch (_) {
            payload = { success: false, message: "Invalid JSON response from server." };
        }

        if (response.status === 401 && redirectOn401) {
            window.location.href = "login.html";
            throw new Error(payload.message || "Authentication required.");
        }

        if (!response.ok || !payload.success) {
            throw new Error(payload.message || `Request failed (${response.status})`);
        }

        return payload;
    }

    async function requireAuth() {
        const res = await request("/auth/me", { method: "GET" }, { redirectOn401: true });
        state.user = res.data.user;
        state.preferences = res.data.preferences || {};
        state.currencySymbol = state.preferences.currency_symbol || "₹";

        if (state.preferences.theme === "dark") {
            document.body.classList.add("theme-dark");
        } else {
            document.body.classList.remove("theme-dark");
        }
        return res.data;
    }

    function renderAppShell(activeKey, pageTitle, pageSubtitle = "") {
        const navItems = [
            { section: "Overview" },
            { key: "dashboard", label: "Dashboard", href: "dashboard.html", icon: "bi-speedometer2" },
            { key: "transactions", label: "Transactions", href: "transactions.html", icon: "bi-arrow-left-right" },
            { section: "Money Management" },
            { key: "income", label: "Income", href: "income.html", icon: "bi-cash-stack" },
            { key: "expenses", label: "Expenses", href: "expenses.html", icon: "bi-credit-card" },
            { key: "budgets", label: "Budgets", href: "budgets.html", icon: "bi-pie-chart" },
            { section: "Intelligence & Analytics" },
            { key: "analytics", label: "Analytics", href: "analytics.html", icon: "bi-bar-chart-line" },
            { key: "ml_insights", label: "ML Insights", href: "ml_insights.html", icon: "bi-cpu" },
            { key: "predictions", label: "Expense Predictions", href: "predictions.html", icon: "bi-graph-up-arrow" },
            { section: "Account" },
            { key: "profile", label: "Profile", href: "profile.html", icon: "bi-person-circle" },
            { key: "settings", label: "Settings", href: "settings.html", icon: "bi-sliders" },
        ];

        const linksHtml = navItems.map((item) => {
            if (item.section) {
                return `<div class="sidebar-section-label">${escapeHtml(item.section)}</div>`;
            }
            const activeCls = item.key === activeKey ? "active" : "";
            return `
                <a class="sidebar-link ${activeCls}" href="${item.href}">
                    <i class="bi ${item.icon}"></i>
                    <span>${escapeHtml(item.label)}</span>
                </a>
            `;
        }).join("");

        const sidebarEl = document.getElementById("app-sidebar");
        if (sidebarEl) {
            sidebarEl.innerHTML = `
                <div class="sidebar-brand">
                    <div class="brand-mark"><i class="bi bi-wallet2"></i></div>
                    <div>
                        <div class="sidebar-brand-title">FinSight AI</div>
                        <div class="sidebar-brand-sub">Personal Finance</div>
                    </div>
                </div>
                <nav class="sidebar-nav">${linksHtml}</nav>
                <div class="sidebar-footer">
                    <button id="btn-logout" class="btn btn-outline-light btn-sm w-100">
                        <i class="bi bi-box-arrow-right me-1"></i> Logout
                    </button>
                </div>
            `;
        }

        const topbarEl = document.getElementById("app-topbar");
        const userName = state.user ? state.user.full_name : "Account";
        if (topbarEl) {
            topbarEl.innerHTML = `
                <div class="d-flex align-items-center gap-3">
                    <button id="btn-toggle-sidebar" class="btn btn-outline-secondary btn-sm d-lg-none" aria-label="Toggle Menu">
                        <i class="bi bi-list fs-5"></i>
                    </button>
                    <div>
                        <h5 class="mb-0 fw-bold">${escapeHtml(pageTitle)}</h5>
                        ${pageSubtitle ? `<small class="text-muted">${escapeHtml(pageSubtitle)}</small>` : ""}
                    </div>
                </div>
                <div class="d-flex align-items-center gap-2">
                    <a href="expenses.html" class="btn btn-primary btn-sm d-none sm-inline-block d-sm-inline-flex align-items-center gap-1">
                        <i class="bi bi-plus-lg"></i> Add Expense
                    </a>
                    <span class="badge rounded-pill text-bg-light border px-3 py-2">
                        <i class="bi bi-person-fill text-primary me-1"></i>
                        <span id="topbar-user-name">${escapeHtml(userName)}</span>
                    </span>
                </div>
            `;
        }

        const backdrop = document.getElementById("sidebar-backdrop");
        const toggleBtn = document.getElementById("btn-toggle-sidebar");
        if (toggleBtn && sidebarEl && backdrop) {
            toggleBtn.addEventListener("click", () => {
                sidebarEl.classList.toggle("open");
                backdrop.classList.toggle("show");
            });
            backdrop.addEventListener("click", () => {
                sidebarEl.classList.remove("open");
                backdrop.classList.remove("show");
            });
        }

        const logoutBtn = document.getElementById("btn-logout");
        if (logoutBtn) {
            logoutBtn.addEventListener("click", async () => {
                try {
                    await request("/auth/logout", { method: "POST" }, { redirectOn401: false });
                } catch (_) {
                    // Proceed to login page even if session already expired
                }
                window.location.href = "login.html";
            });
        }
    }

    return {
        API_BASE,
        state,
        request,
        requireAuth,
        renderAppShell,
        showToast,
        escapeHtml,
        formatCurrency,
        currentMonthStr,
        todayStr,
    };
})();
