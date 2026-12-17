/**
 * Authentication, Registration, Profile, Change Password, and Settings Controllers
 */

document.addEventListener("DOMContentLoaded", async () => {
    const pageType = document.body.dataset.page;

    if (pageType === "login") {
        initLoginPage();
    } else if (pageType === "register") {
        initRegisterPage();
    } else if (pageType === "profile") {
        await initProfilePage();
    } else if (pageType === "settings") {
        await initSettingsPage();
    }
});

function initLoginPage() {
    const form = document.getElementById("login-form");
    const alertBox = document.getElementById("login-alert");
    if (!form) return;

    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        alertBox.classList.add("d-none");
        const btn = form.querySelector("button[type='submit']");
        btn.disabled = true;

        try {
            await FinanceAPI.request(
                "/auth/login",
                {
                    method: "POST",
                    body: {
                        email: document.getElementById("login-email").value.trim(),
                        password: document.getElementById("login-password").value,
                    },
                },
                { redirectOn401: false }
            );
            window.location.href = "dashboard.html";
        } catch (err) {
            alertBox.textContent = err.message;
            alertBox.classList.remove("d-none");
        } finally {
            btn.disabled = false;
        }
    });
}

function initRegisterPage() {
    const form = document.getElementById("register-form");
    const alertBox = document.getElementById("register-alert");
    if (!form) return;

    form.addEventListener("submit", async (e) => {
        e.preventDefault();
        alertBox.classList.add("d-none");

        const password = document.getElementById("reg-password").value;
        const confirm = document.getElementById("reg-confirm-password").value;
        if (password !== confirm) {
            alertBox.textContent = "Passwords do not match.";
            alertBox.classList.remove("d-none");
            return;
        }

        const btn = form.querySelector("button[type='submit']");
        btn.disabled = true;

        try {
            await FinanceAPI.request(
                "/auth/register",
                {
                    method: "POST",
                    body: {
                        full_name: document.getElementById("reg-name").value.trim(),
                        email: document.getElementById("reg-email").value.trim(),
                        phone: document.getElementById("reg-phone").value.trim() || null,
                        occupation: document.getElementById("reg-occupation").value.trim() || null,
                        monthly_income_target: document.getElementById("reg-income-target").value || 0,
                        password,
                    },
                },
                { redirectOn401: false }
            );
            window.location.href = "dashboard.html";
        } catch (err) {
            alertBox.textContent = err.message;
            alertBox.classList.remove("d-none");
        } finally {
            btn.disabled = false;
        }
    });
}

async function initProfilePage() {
    try {
        const data = await FinanceAPI.requireAuth();
        FinanceAPI.renderAppShell("profile", "My Profile", "Manage personal information and account security");

        const user = data.user;
        document.getElementById("prof-name").value = user.full_name || "";
        document.getElementById("prof-email").value = user.email || "";
        document.getElementById("prof-phone").value = user.phone || "";
        document.getElementById("prof-occupation").value = user.occupation || "";
        document.getElementById("prof-income-target").value = user.monthly_income_target ?? 0;

        document.getElementById("profile-form").addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
                const res = await FinanceAPI.request("/auth/profile", {
                    method: "PUT",
                    body: {
                        full_name: document.getElementById("prof-name").value.trim(),
                        phone: document.getElementById("prof-phone").value.trim() || null,
                        occupation: document.getElementById("prof-occupation").value.trim() || null,
                        monthly_income_target: document.getElementById("prof-income-target").value || 0,
                    },
                });
                const topName = document.getElementById("topbar-user-name");
                if (topName) topName.textContent = res.data.user.full_name;
                FinanceAPI.showToast("Profile updated successfully.", "success");
            } catch (err) {
                FinanceAPI.showToast(err.message, "error");
            }
        });

        document.getElementById("password-form").addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
                await FinanceAPI.request("/auth/change-password", {
                    method: "PUT",
                    body: {
                        current_password: document.getElementById("curr-password").value,
                        new_password: document.getElementById("new-password").value,
                        confirm_password: document.getElementById("confirm-new-password").value,
                    },
                });
                e.target.reset();
                FinanceAPI.showToast("Password changed successfully.", "success");
            } catch (err) {
                FinanceAPI.showToast(err.message, "error");
            }
        });
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
}

async function initSettingsPage() {
    try {
        const data = await FinanceAPI.requireAuth();
        FinanceAPI.renderAppShell("settings", "Settings & Preferences", "Configure currency, savings targets, and budget alerts");

        const prefs = data.preferences || {};
        document.getElementById("pref-currency").value = prefs.currency_code || "INR";
        document.getElementById("pref-savings-goal").value = prefs.monthly_savings_goal ?? 0;
        document.getElementById("pref-theme").value = prefs.theme || "light";
        document.getElementById("pref-alert-75").checked = Boolean(prefs.budget_alert_75 ?? true);
        document.getElementById("pref-alert-90").checked = Boolean(prefs.budget_alert_90 ?? true);
        document.getElementById("pref-alert-100").checked = Boolean(prefs.budget_alert_100 ?? true);
        document.getElementById("pref-auto-cat").checked = Boolean(prefs.auto_categorize_enabled ?? true);

        document.getElementById("settings-form").addEventListener("submit", async (e) => {
            e.preventDefault();
            try {
                const res = await FinanceAPI.request("/auth/preferences", {
                    method: "PUT",
                    body: {
                        currency_code: document.getElementById("pref-currency").value,
                        monthly_savings_goal: document.getElementById("pref-savings-goal").value || 0,
                        theme: document.getElementById("pref-theme").value,
                        budget_alert_75: document.getElementById("pref-alert-75").checked,
                        budget_alert_90: document.getElementById("pref-alert-90").checked,
                        budget_alert_100: document.getElementById("pref-alert-100").checked,
                        auto_categorize_enabled: document.getElementById("pref-auto-cat").checked,
                    },
                });
                const updated = res.data.preferences;
                document.body.classList.toggle("theme-dark", updated.theme === "dark");
                FinanceAPI.showToast("Preferences saved successfully.", "success");
            } catch (err) {
                FinanceAPI.showToast(err.message, "error");
            }
        });
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
}
