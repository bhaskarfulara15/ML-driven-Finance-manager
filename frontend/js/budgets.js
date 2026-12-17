/**
 * Budget Management Module: Overall & Category-wise Budgets with 75%/90%/100% Alerts
 */

let budgetsCache = [];

document.addEventListener("DOMContentLoaded", async () => {
    try {
        await FinanceAPI.requireAuth();
        FinanceAPI.renderAppShell(
            "budgets",
            "Budget Management",
            "Plan monthly and category-wise spending limits with utilization alerts"
        );

        const monthInput = document.getElementById("bud-month");
        const filterMonth = document.getElementById("bud-filter-month");
        const currentMonth = FinanceAPI.currentMonthStr();
        monthInput.value = currentMonth;
        filterMonth.value = currentMonth;

        filterMonth.addEventListener("change", () => loadBudgets(filterMonth.value));
        document.getElementById("bud-show-all").addEventListener("click", () => {
            filterMonth.value = "";
            loadBudgets("");
        });
        document.getElementById("budget-form").addEventListener("submit", handleBudgetSubmit);
        document.getElementById("bud-cancel-edit").addEventListener("click", resetBudgetForm);

        await loadBudgets(currentMonth);
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
});

function resetBudgetForm() {
    document.getElementById("budget-form").reset();
    document.getElementById("bud-id").value = "";
    document.getElementById("bud-month").value = FinanceAPI.currentMonthStr();
    document.getElementById("bud-form-title").textContent = "Create Budget";
    document.getElementById("bud-submit-btn").textContent = "Save Budget";
    document.getElementById("bud-cancel-edit").classList.add("d-none");
}

async function handleBudgetSubmit(e) {
    e.preventDefault();
    const editId = document.getElementById("bud-id").value;
    const payload = {
        category_name: document.getElementById("bud-category").value,
        budget_month: document.getElementById("bud-month").value,
        budget_amount: document.getElementById("bud-amount").value,
    };

    try {
        if (editId) {
            await FinanceAPI.request(`/budgets/${editId}`, { method: "PUT", body: payload });
            FinanceAPI.showToast("Budget updated successfully.", "success");
        } else {
            await FinanceAPI.request("/budgets", { method: "POST", body: payload });
            FinanceAPI.showToast("Budget created successfully.", "success");
        }
        resetBudgetForm();
        const activeMonth = document.getElementById("bud-filter-month").value;
        await loadBudgets(activeMonth);
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
}

async function loadBudgets(monthFilter = "") {
    const query = monthFilter ? `?month=${encodeURIComponent(monthFilter)}` : "";
    const res = await FinanceAPI.request(`/budgets${query}`);
    const d = res.data;
    budgetsCache = d.budgets || [];
    const sym = FinanceAPI.state.currencySymbol;
    const s = d.summary;

    document.getElementById("bud-total").textContent = FinanceAPI.formatCurrency(s.total_budget, sym);
    document.getElementById("bud-spent").textContent = FinanceAPI.formatCurrency(s.total_spent, sym);
    document.getElementById("bud-remaining").textContent = FinanceAPI.formatCurrency(s.remaining_budget, sym);
    document.getElementById("bud-util-pct").textContent = `${s.overall_utilization_pct}%`;

    // Render 75% / 90% / 100% Budget Utilization Notifications
    const alertsEl = document.getElementById("budget-alerts-container");
    const alerts = d.alerts || [];
    if (!alerts.length) {
        alertsEl.innerHTML = "";
    } else {
        alertsEl.innerHTML = alerts.map((a) => {
            const cls = a.alert_level === "100"
                ? "alert-danger"
                : a.alert_level === "90"
                    ? "alert-warning"
                    : "alert-info";
            return `
                <div class="alert ${cls} py-2 px-3 d-flex align-items-center justify-content-between mb-2">
                    <span><i class="bi bi-bell-fill me-2"></i>${FinanceAPI.escapeHtml(a.message)}</span>
                    <span class="badge bg-dark">${a.percentage_utilized}%</span>
                </div>
            `;
        }).join("");
    }

    const container = document.getElementById("budgets-list");
    if (!budgetsCache.length) {
        container.innerHTML = `<div class="empty-state"><i class="bi bi-pie-chart"></i>No budgets configured for this period. Create one on the left!</div>`;
        return;
    }

    container.innerHTML = budgetsCache.map((b) => {
        const pct = Math.min(100, b.percentage_utilized);
        const barColor = b.percentage_utilized >= 100
            ? "bg-danger"
            : b.percentage_utilized >= 90
                ? "bg-warning"
                : b.percentage_utilized >= 75
                    ? "bg-info"
                    : "bg-success";
        return `
            <div class="fintech-card p-3 mb-3">
                <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
                    <div>
                        <span class="fw-bold fs-6">${FinanceAPI.escapeHtml(b.category_name)}</span>
                        <span class="badge text-bg-light border ms-2">${FinanceAPI.escapeHtml(b.budget_month)}</span>
                        ${b.alert_level !== "normal" ? `<span class="badge bg-danger ms-1">${b.alert_level}%+ Alert</span>` : ""}
                    </div>
                    <div class="d-flex gap-2">
                        <button class="btn btn-sm btn-outline-primary" onclick="editBudget(${b.budget_id})">
                            <i class="bi bi-pencil"></i> Edit
                        </button>
                        <button class="btn btn-sm btn-outline-danger" onclick="deleteBudget(${b.budget_id})">
                            <i class="bi bi-trash"></i>
                        </button>
                    </div>
                </div>
                <div class="progress mb-2" style="height: 10px;">
                    <div class="progress-bar ${barColor}" style="width: ${pct}%"></div>
                </div>
                <div class="d-flex flex-wrap justify-content-between small text-muted tabular-nums">
                    <span>Spent: <strong class="text-danger">${FinanceAPI.formatCurrency(b.amount_spent, sym)}</strong></span>
                    <span>Budget: <strong>${FinanceAPI.formatCurrency(b.budget_amount, sym)}</strong></span>
                    <span>Remaining: <strong class="${b.remaining_amount < 0 ? "text-danger" : "text-success"}">${FinanceAPI.formatCurrency(b.remaining_amount, sym)}</strong></span>
                    <span>Utilized: <strong>${b.percentage_utilized}%</strong></span>
                </div>
            </div>
        `;
    }).join("");
}

function editBudget(budgetId) {
    const b = budgetsCache.find((item) => item.budget_id === budgetId);
    if (!b) return;
    document.getElementById("bud-id").value = b.budget_id;
    document.getElementById("bud-category").value = b.category_name;
    document.getElementById("bud-month").value = b.budget_month;
    document.getElementById("bud-amount").value = b.budget_amount;
    document.getElementById("bud-form-title").textContent = "Edit Budget";
    document.getElementById("bud-submit-btn").textContent = "Update Budget";
    document.getElementById("bud-cancel-edit").classList.remove("d-none");
}

async function deleteBudget(budgetId) {
    if (!confirm("Delete this budget?")) return;
    try {
        await FinanceAPI.request(`/budgets/${budgetId}`, { method: "DELETE" });
        FinanceAPI.showToast("Budget deleted.", "success");
        const activeMonth = document.getElementById("bud-filter-month").value;
        await loadBudgets(activeMonth);
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
}
