/**
 * Main Dashboard: KPI Summary Cards, 6 Interactive Charts, ML Insights & Recommendations
 */

const dashboardCharts = {};

document.addEventListener("DOMContentLoaded", async () => {
    try {
        await FinanceAPI.requireAuth();
        FinanceAPI.renderAppShell(
            "dashboard",
            "Financial Dashboard",
            "Real-time financial overview, ML forecasts, and personalized insights"
        );

        const monthInput = document.getElementById("dash-month-filter");
        if (monthInput) {
            monthInput.value = FinanceAPI.currentMonthStr();
            monthInput.addEventListener("change", () => loadDashboard(monthInput.value));
        }

        await loadDashboard(monthInput ? monthInput.value : FinanceAPI.currentMonthStr());
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
});

async function loadDashboard(month) {
    const query = month ? `?month=${encodeURIComponent(month)}` : "";
    const res = await FinanceAPI.request(`/dashboard${query}`);
    const d = res.data;
    const sym = d.currency_symbol || FinanceAPI.state.currencySymbol;
    const s = d.summary;

    document.getElementById("kpi-total-income").textContent = FinanceAPI.formatCurrency(s.total_income, sym);
    document.getElementById("kpi-total-expenses").textContent = FinanceAPI.formatCurrency(s.total_expenses, sym);
    document.getElementById("kpi-current-savings").textContent = FinanceAPI.formatCurrency(s.current_savings, sym);
    document.getElementById("kpi-savings-pct").textContent = `${s.savings_percentage}% savings rate`;
    document.getElementById("kpi-remaining-budget").textContent = FinanceAPI.formatCurrency(s.remaining_budget, sym);
    document.getElementById("kpi-budget-sub").textContent = `Out of ${FinanceAPI.formatCurrency(s.total_budget, sym)} budget`;
    document.getElementById("kpi-total-transactions").textContent = s.total_transactions;
    document.getElementById("kpi-highest-cat").textContent = s.highest_spending_category;
    document.getElementById("kpi-highest-cat-amt").textContent = FinanceAPI.formatCurrency(s.highest_spending_amount, sym);
    document.getElementById("kpi-avg-daily").textContent = FinanceAPI.formatCurrency(s.average_daily_spending, sym);

    // ML Insights Cards
    const ml = d.ml_summary;
    const pred = ml.next_month_prediction;
    const predValEl = document.getElementById("ml-predicted-expense");
    const predMsgEl = document.getElementById("ml-predicted-msg");
    if (pred && pred.has_sufficient_data && pred.predicted_amount !== null) {
        predValEl.textContent = `${FinanceAPI.formatCurrency(pred.predicted_amount, sym)} (Estimate)`;
        predMsgEl.textContent = `${pred.target_month} forecast from ${pred.historical_months_count} months of data`;
    } else {
        predValEl.textContent = "Need More Data";
        predMsgEl.textContent = pred ? pred.message : "Add at least 3 months of expenses.";
    }

    const cluster = ml.spending_profile;
    const clusterValEl = document.getElementById("ml-spending-profile");
    const clusterMsgEl = document.getElementById("ml-spending-msg");
    if (cluster && cluster.has_sufficient_data) {
        clusterValEl.textContent = cluster.spending_profile;
        clusterMsgEl.textContent = cluster.description || "K-Means behavioral classification";
    } else {
        clusterValEl.textContent = "Insufficient Data";
        clusterMsgEl.textContent = cluster ? cluster.message : "Record at least 3 expenses.";
    }

    document.getElementById("ml-auto-cat-count").textContent = ml.auto_categorized_count;
    document.getElementById("ml-corrected-count").textContent = `${ml.manually_corrected_count} manually refined`;

    renderRecommendationsList(d.recommendations || []);
    renderRecentTransactions(d.recent_transactions || [], sym);
    renderDashboardCharts(d.charts, sym);
}

function renderRecommendationsList(items) {
    const container = document.getElementById("dashboard-recommendations");
    if (!items.length) {
        container.innerHTML = `<div class="empty-state"><i class="bi bi-lightbulb"></i>No active recommendations right now.</div>`;
        return;
    }
    container.innerHTML = items.map((rec) => `
        <div class="recommendation-item priority-${FinanceAPI.escapeHtml(rec.priority || "medium")}">
            <div>
                <div class="fw-semibold small">${FinanceAPI.escapeHtml(rec.title)}</div>
                <div class="text-muted small mt-1">${FinanceAPI.escapeHtml(rec.message)}</div>
            </div>
            ${rec.recommendation_id ? `
                <button class="btn btn-sm btn-link text-muted p-0" title="Dismiss" onclick="dismissRec(${rec.recommendation_id})">
                    <i class="bi bi-x-lg"></i>
                </button>
            ` : ""}
        </div>
    `).join("");
}

async function dismissRec(recId) {
    try {
        await FinanceAPI.request(`/recommendations/${recId}/dismiss`, { method: "PUT" });
        const monthInput = document.getElementById("dash-month-filter");
        await loadDashboard(monthInput ? monthInput.value : FinanceAPI.currentMonthStr());
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
}

function renderRecentTransactions(rows, sym) {
    const tbody = document.getElementById("recent-transactions-body");
    if (!rows.length) {
        tbody.innerHTML = `<tr><td colspan="5" class="text-center text-muted py-4">No transactions recorded yet. Add your first expense or income!</td></tr>`;
        return;
    }
    tbody.innerHTML = rows.map((tx) => `
        <tr>
            <td>${FinanceAPI.escapeHtml(tx.date)}</td>
            <td class="fw-medium">${FinanceAPI.escapeHtml(tx.description)}</td>
            <td>
                <span class="badge rounded-pill text-bg-light border">${FinanceAPI.escapeHtml(tx.category)}</span>
                ${tx.is_auto_categorized ? `<span class="badge badge-ml ms-1">ML</span>` : ""}
            </td>
            <td>${FinanceAPI.escapeHtml(tx.payment_method)}</td>
            <td class="text-end fw-semibold text-danger tabular-nums">-${FinanceAPI.formatCurrency(tx.amount, sym)}</td>
        </tr>
    `).join("");
}

function destroyChart(id) {
    if (dashboardCharts[id]) {
        dashboardCharts[id].destroy();
        delete dashboardCharts[id];
    }
}

function renderDashboardCharts(charts, sym) {
    // 1. Income vs Expenses (Bar)
    destroyChart("incomeVsExpense");
    dashboardCharts.incomeVsExpense = new Chart(document.getElementById("chart-income-expense"), {
        type: "bar",
        data: {
            labels: charts.income_vs_expenses.labels,
            datasets: [
                {
                    label: "Income",
                    data: charts.income_vs_expenses.income,
                    backgroundColor: "rgba(16, 185, 129, 0.8)",
                    borderRadius: 6,
                },
                {
                    label: "Expenses",
                    data: charts.income_vs_expenses.expenses,
                    backgroundColor: "rgba(239, 68, 68, 0.8)",
                    borderRadius: 6,
                },
            ],
        },
        options: { responsive: true, maintainAspectRatio: false },
    });

    // 2. Category-wise Expense Distribution (Doughnut)
    destroyChart("categoryDist");
    dashboardCharts.categoryDist = new Chart(document.getElementById("chart-category-dist"), {
        type: "doughnut",
        data: {
            labels: charts.category_distribution.labels,
            datasets: [{
                data: charts.category_distribution.values,
                backgroundColor: [
                    "#ef4444", "#f97316", "#8b5cf6", "#ec4899", "#eab308",
                    "#3b82f6", "#10b981", "#6366f1", "#06b6d4", "#64748b",
                ],
            }],
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: "bottom" } } },
    });

    // 3. Monthly Spending Trends (Line)
    destroyChart("spendingTrends");
    dashboardCharts.spendingTrends = new Chart(document.getElementById("chart-spending-trends"), {
        type: "line",
        data: {
            labels: charts.monthly_spending_trends.labels,
            datasets: [{
                label: `Monthly Spending (${sym})`,
                data: charts.monthly_spending_trends.values,
                borderColor: "#ef4444",
                backgroundColor: "rgba(239, 68, 68, 0.12)",
                fill: true,
                tension: 0.3,
            }],
        },
        options: { responsive: true, maintainAspectRatio: false },
    });

    // 4. Monthly Savings Trends (Line)
    destroyChart("savingsTrends");
    dashboardCharts.savingsTrends = new Chart(document.getElementById("chart-savings-trends"), {
        type: "line",
        data: {
            labels: charts.monthly_savings_trends.labels,
            datasets: [{
                label: `Monthly Savings (${sym})`,
                data: charts.monthly_savings_trends.values,
                borderColor: "#10b981",
                backgroundColor: "rgba(16, 185, 129, 0.15)",
                fill: true,
                tension: 0.3,
            }],
        },
        options: { responsive: true, maintainAspectRatio: false },
    });

    // 5. Budget Utilization (Horizontal Bar)
    destroyChart("budgetUtil");
    dashboardCharts.budgetUtil = new Chart(document.getElementById("chart-budget-util"), {
        type: "bar",
        data: {
            labels: charts.budget_utilization.map((b) => b.category),
            datasets: [{
                label: "Utilization %",
                data: charts.budget_utilization.map((b) => b.utilization_pct),
                backgroundColor: charts.budget_utilization.map((b) =>
                    b.utilization_pct >= 100 ? "#ef4444" : b.utilization_pct >= 75 ? "#f59e0b" : "#3b82f6"
                ),
                borderRadius: 6,
            }],
        },
        options: {
            indexAxis: "y",
            responsive: true,
            maintainAspectRatio: false,
            scales: { x: { beginAtZero: true, suggestedMax: 100 } },
        },
    });

    // 6. Expense Prediction Chart (Historical + Next Month Estimate)
    destroyChart("expensePred");
    const ep = charts.expense_prediction;
    const histLabels = ep.historical.map((h) => h.month);
    const histVals = ep.historical.map((h) => h.total_expense);
    const predLabels = [...histLabels];
    const actualSeries = [...histVals];
    const forecastSeries = new Array(Math.max(0, histVals.length - 1)).fill(null);

    if (ep.has_sufficient_data && ep.predicted_amount !== null) {
        if (histVals.length > 0) forecastSeries.push(histVals[histVals.length - 1]);
        predLabels.push(`${ep.predicted_month} (Est.)`);
        actualSeries.push(null);
        forecastSeries.push(ep.predicted_amount);
    }

    dashboardCharts.expensePred = new Chart(document.getElementById("chart-expense-prediction"), {
        type: "line",
        data: {
            labels: predLabels,
            datasets: [
                {
                    label: "Actual Monthly Expense",
                    data: actualSeries,
                    borderColor: "#2563eb",
                    backgroundColor: "rgba(37, 99, 235, 0.1)",
                    tension: 0.25,
                },
                {
                    label: "Linear Regression Forecast (Estimate)",
                    data: forecastSeries,
                    borderColor: "#7c3aed",
                    borderDash: [6, 6],
                    tension: 0.25,
                },
            ],
        },
        options: { responsive: true, maintainAspectRatio: false },
    });
}
