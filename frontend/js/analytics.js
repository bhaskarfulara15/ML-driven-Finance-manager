/**
 * Financial Analytics Module: Daily, Weekly, Monthly, Yearly, Category & Budget Analysis
 */

const analyticsCharts = {};

document.addEventListener("DOMContentLoaded", async () => {
    try {
        await FinanceAPI.requireAuth();
        FinanceAPI.renderAppShell(
            "analytics",
            "Financial Analytics",
            "Deep-dive analysis across daily, weekly, monthly, yearly, and category trends"
        );

        document.getElementById("analytics-filter-form").addEventListener("submit", async (e) => {
            e.preventDefault();
            await loadAnalytics();
        });

        document.getElementById("ana-reset").addEventListener("click", async () => {
            document.getElementById("analytics-filter-form").reset();
            await loadAnalytics();
        });

        await loadAnalytics();
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
});

function destroyAnalyticsChart(key) {
    if (analyticsCharts[key]) {
        analyticsCharts[key].destroy();
        delete analyticsCharts[key];
    }
}

async function loadAnalytics() {
    const params = new URLSearchParams();
    const start = document.getElementById("ana-start").value;
    const end = document.getElementById("ana-end").value;
    const cat = document.getElementById("ana-category").value;

    if (start) params.set("start_date", start);
    if (end) params.set("end_date", end);
    if (cat) params.set("category", cat);

    const query = params.toString() ? `?${params.toString()}` : "";
    const res = await FinanceAPI.request(`/analytics${query}`);
    const d = res.data;
    const sym = d.currency_symbol || FinanceAPI.state.currencySymbol;
    const k = d.kpis;

    document.getElementById("ana-total-income").textContent = FinanceAPI.formatCurrency(k.total_income, sym);
    document.getElementById("ana-total-expenses").textContent = FinanceAPI.formatCurrency(k.total_expenses, sym);
    document.getElementById("ana-net-savings").textContent = FinanceAPI.formatCurrency(k.net_savings, sym);
    document.getElementById("ana-avg-tx").textContent = FinanceAPI.formatCurrency(k.average_transaction, sym);

    document.getElementById("ana-highest-exp").textContent = k.highest_expense
        ? `${FinanceAPI.formatCurrency(k.highest_expense.amount, sym)} (${k.highest_expense.description})`
        : "N/A";
    document.getElementById("ana-lowest-exp").textContent = k.lowest_expense
        ? `${FinanceAPI.formatCurrency(k.lowest_expense.amount, sym)} (${k.lowest_expense.description})`
        : "N/A";

    renderSeriesChart("daily", "chart-daily", "Daily Expenses", d.daily_analysis, "#2563eb", "bar");
    renderSeriesChart("weekly", "chart-weekly", "Weekly Expenses", d.weekly_analysis, "#f97316", "bar");
    renderSeriesChart("monthly", "chart-monthly", "Monthly Expenses", d.monthly_analysis, "#ef4444", "line");
    renderSeriesChart("yearly", "chart-yearly", "Yearly Expenses", d.yearly_analysis, "#6366f1", "bar");

    // Income vs Expenses vs Savings
    destroyAnalyticsChart("incExpSav");
    analyticsCharts.incExpSav = new Chart(document.getElementById("chart-ana-inc-exp"), {
        type: "bar",
        data: {
            labels: d.income_vs_expenses.labels,
            datasets: [
                { label: "Income", data: d.income_vs_expenses.income, backgroundColor: "rgba(16,185,129,0.8)" },
                { label: "Expenses", data: d.income_vs_expenses.expenses, backgroundColor: "rgba(239,68,68,0.8)" },
                { label: "Savings", data: d.income_vs_expenses.savings, backgroundColor: "rgba(37,99,235,0.8)" },
            ],
        },
        options: { responsive: true, maintainAspectRatio: false },
    });

    // Category Breakdown Table
    const catBody = document.getElementById("ana-category-body");
    if (!d.category_expenditure.length) {
        catBody.innerHTML = `<tr><td colspan="5" class="text-center text-muted py-3">No category expenses found.</td></tr>`;
    } else {
        catBody.innerHTML = d.category_expenditure.map((row) => `
            <tr>
                <td class="fw-medium">${FinanceAPI.escapeHtml(row.category)}</td>
                <td>${row.count}</td>
                <td class="tabular-nums">${FinanceAPI.formatCurrency(row.average, sym)}</td>
                <td class="fw-semibold text-danger tabular-nums">${FinanceAPI.formatCurrency(row.total, sym)}</td>
                <td>${row.share_pct}%</td>
            </tr>
        `).join("");
    }

    // Budget Performance Table
    const budBody = document.getElementById("ana-budget-body");
    if (!d.budget_performance.length) {
        budBody.innerHTML = `<tr><td colspan="5" class="text-center text-muted py-3">No budgets recorded yet.</td></tr>`;
    } else {
        budBody.innerHTML = d.budget_performance.map((b) => `
            <tr>
                <td>${FinanceAPI.escapeHtml(b.budget_month)}</td>
                <td>${FinanceAPI.escapeHtml(b.category_name)}</td>
                <td class="tabular-nums">${FinanceAPI.formatCurrency(b.budget_amount, sym)}</td>
                <td class="tabular-nums text-danger">${FinanceAPI.formatCurrency(b.amount_spent, sym)}</td>
                <td>
                    <span class="badge ${b.utilization_pct >= 100 ? "bg-danger" : b.utilization_pct >= 75 ? "bg-warning text-dark" : "bg-success"}">
                        ${b.utilization_pct}%
                    </span>
                </td>
            </tr>
        `).join("");
    }
}

function renderSeriesChart(key, canvasId, label, series, color, type) {
    destroyAnalyticsChart(key);
    analyticsCharts[key] = new Chart(document.getElementById(canvasId), {
        type,
        data: {
            labels: series.labels,
            datasets: [{
                label,
                data: series.values,
                borderColor: color,
                backgroundColor: type === "line" ? "rgba(239,68,68,0.15)" : color,
                fill: type === "line",
                tension: 0.3,
                borderRadius: 5,
            }],
        },
        options: { responsive: true, maintainAspectRatio: false },
    });
}
