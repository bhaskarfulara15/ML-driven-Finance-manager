/**
 * ML Insights & Expense Predictions Page Controller
 * Covers the 3 core ML Models:
 *   A. Random Forest Classifier (Expense Categorization)
 *   B. Linear Regression (Monthly Expense Prediction)
 *   C. K-Means Clustering (Spending Behavior Analysis)
 */

const mlCharts = {};

document.addEventListener("DOMContentLoaded", async () => {
    const pageType = document.body.dataset.page || "ml_insights";
    try {
        await FinanceAPI.requireAuth();
        if (pageType === "predictions") {
            FinanceAPI.renderAppShell(
                "predictions",
                "Expense Predictions",
                "Linear Regression monthly forecast based on your MySQL history"
            );
        } else {
            FinanceAPI.renderAppShell(
                "ml_insights",
                "Machine Learning Insights",
                "Local Scikit-learn models: Random Forest, Linear Regression & K-Means"
            );
        }

        const retrainBtn = document.getElementById("btn-retrain-rf");
        if (retrainBtn) {
            retrainBtn.addEventListener("click", handleRetrainRandomForest);
        }

        const testForm = document.getElementById("ml-quick-test-form");
        if (testForm) {
            testForm.addEventListener("submit", handleQuickCategorizeTest);
        }

        await loadMLInsights(pageType);
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
});

function destroyMlChart(key) {
    if (mlCharts[key]) {
        mlCharts[key].destroy();
        delete mlCharts[key];
    }
}

async function handleQuickCategorizeTest(e) {
    e.preventDefault();
    const desc = document.getElementById("ml-test-desc").value.trim();
    const amt = document.getElementById("ml-test-amt").value || 0;
    const out = document.getElementById("ml-test-result");
    try {
        const res = await FinanceAPI.request("/ml/categorize", {
            method: "POST",
            body: { description: desc, amount: amt },
        });
        const d = res.data;
        out.classList.remove("d-none");
        out.innerHTML = `
            <strong>Predicted:</strong> ${FinanceAPI.escapeHtml(d.predicted_category)}
            (${d.confidence_percent}% confidence)
            ${d.low_confidence ? `<span class="badge bg-warning text-dark ms-2">Low confidence — manual selection advised</span>` : ""}
        `;
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
}

async function handleRetrainRandomForest() {
    const btn = document.getElementById("btn-retrain-rf");
    btn.disabled = true;
    try {
        const res = await FinanceAPI.request("/ml/retrain-categories", { method: "POST" });
        FinanceAPI.showToast(
            `Model retrained with ${res.data.user_corrections_included} user corrections! Accuracy: ${(res.data.metrics.accuracy * 100).toFixed(1)}%`,
            "success"
        );
        await loadMLInsights(document.body.dataset.page || "ml_insights");
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    } finally {
        btn.disabled = false;
    }
}

async function loadMLInsights(pageType) {
    const res = await FinanceAPI.request("/ml/insights");
    const d = res.data;
    const sym = d.currency_symbol || FinanceAPI.state.currencySymbol;

    // Section B: Linear Regression (rendered on both ml_insights.html and predictions.html)
    renderPredictionSection(d.expense_prediction, sym);

    if (pageType === "predictions") {
        return;
    }

    // Section A: Random Forest Categorization
    const cat = d.categorization;
    const rfMetrics = cat.metrics || {};
    document.getElementById("rf-accuracy").textContent = rfMetrics.accuracy !== undefined ? `${(rfMetrics.accuracy * 100).toFixed(1)}%` : "N/A";
    document.getElementById("rf-precision").textContent = rfMetrics.precision !== undefined ? `${(rfMetrics.precision * 100).toFixed(1)}%` : "N/A";
    document.getElementById("rf-recall").textContent = rfMetrics.recall !== undefined ? `${(rfMetrics.recall * 100).toFixed(1)}%` : "N/A";
    document.getElementById("rf-f1").textContent = rfMetrics.f1_score !== undefined ? `${(rfMetrics.f1_score * 100).toFixed(1)}%` : "N/A";
    document.getElementById("rf-auto-count").textContent = cat.auto_categorized_count;
    document.getElementById("rf-corrected-count").textContent = cat.manually_corrected_count;

    const catBody = document.getElementById("ml-categorized-body");
    if (!cat.transactions.length) {
        catBody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-3">No ML-categorized expenses recorded yet.</td></tr>`;
    } else {
        catBody.innerHTML = cat.transactions.map((tx) => `
            <tr>
                <td>${FinanceAPI.escapeHtml(tx.expense_date)}</td>
                <td class="fw-medium">${FinanceAPI.escapeHtml(tx.description)}</td>
                <td>${FinanceAPI.escapeHtml(tx.predicted_category || "-")}</td>
                <td>${tx.prediction_confidence !== null ? `${Math.round(tx.prediction_confidence * 100)}%` : "-"}</td>
                <td><span class="badge text-bg-light border">${FinanceAPI.escapeHtml(tx.category_name)}</span></td>
                <td>
                    ${tx.is_manually_corrected
                        ? `<span class="badge badge-warning-soft">Manually Corrected</span>`
                        : `<span class="badge badge-ml">Auto Accepted</span>`}
                </td>
            </tr>
        `).join("");
    }

    // Section C: K-Means Spending Behavior
    renderClusteringSection(d.spending_behavior, sym);
}

function renderPredictionSection(pred, sym) {
    const valEl = document.getElementById("lr-predicted-amount");
    const msgEl = document.getElementById("lr-status-message");
    const metricsEl = document.getElementById("lr-metrics-row");

    if (pred.has_sufficient_data && pred.predicted_amount !== null) {
        valEl.textContent = `${FinanceAPI.formatCurrency(pred.predicted_amount, sym)} (Estimate)`;
        msgEl.className = "alert alert-primary py-2 px-3 small";
        msgEl.textContent = pred.message;
    } else {
        valEl.textContent = "Insufficient History";
        msgEl.className = "alert alert-warning py-2 px-3 small";
        msgEl.textContent = pred.message;
    }

    const m = pred.metrics || {};
    metricsEl.innerHTML = `
        <div class="col-6 col-md-3"><div class="p-2 border rounded text-center"><div class="small text-muted">MAE</div><div class="fw-bold">${m.mae !== undefined ? FinanceAPI.formatCurrency(m.mae, sym) : "N/A"}</div></div></div>
        <div class="col-6 col-md-3"><div class="p-2 border rounded text-center"><div class="small text-muted">MSE</div><div class="fw-bold">${m.mse !== undefined ? Number(m.mse).toLocaleString() : "N/A"}</div></div></div>
        <div class="col-6 col-md-3"><div class="p-2 border rounded text-center"><div class="small text-muted">RMSE</div><div class="fw-bold">${m.rmse !== undefined ? FinanceAPI.formatCurrency(m.rmse, sym) : "N/A"}</div></div></div>
        <div class="col-6 col-md-3"><div class="p-2 border rounded text-center"><div class="small text-muted">R² Score</div><div class="fw-bold">${m.r2_score !== undefined ? m.r2_score : "N/A"}</div></div></div>
    `;

    // Actual vs Predicted Chart
    destroyMlChart("lrChart");
    const avp = pred.actual_vs_predicted || [];
    const labels = avp.map((r) => r.month);
    const actualData = avp.map((r) => r.actual_expense);
    const predData = avp.map((r) => r.predicted_expense);

    if (pred.has_sufficient_data && pred.predicted_amount !== null) {
        labels.push(`${pred.target_month} (Est.)`);
        actualData.push(null);
        predData.push(pred.predicted_amount);
    }

    mlCharts.lrChart = new Chart(document.getElementById("chart-lr-forecast"), {
        type: "line",
        data: {
            labels,
            datasets: [
                { label: "Actual Monthly Expense", data: actualData, borderColor: "#2563eb", tension: 0.25 },
                { label: "Linear Regression (Fitted & Estimate)", data: predData, borderColor: "#7c3aed", borderDash: [6, 5], tension: 0.25 },
            ],
        },
        options: { responsive: true, maintainAspectRatio: false },
    });

    const histBody = document.getElementById("lr-history-body");
    if (histBody) {
        const hist = pred.historical_months || [];
        if (!hist.length) {
            histBody.innerHTML = `<tr><td colspan="3" class="text-center text-muted py-3">No historical expense months found.</td></tr>`;
        } else {
            histBody.innerHTML = hist.map((h) => `
                <tr>
                    <td>${FinanceAPI.escapeHtml(h.month)}</td>
                    <td>${h.transaction_count}</td>
                    <td class="text-end fw-semibold tabular-nums">${FinanceAPI.formatCurrency(h.total_expense, sym)}</td>
                </tr>
            `).join("");
        }
    }
}

function renderClusteringSection(cluster, sym) {
    const profileEl = document.getElementById("km-profile-label");
    const msgEl = document.getElementById("km-status-message");
    const compBody = document.getElementById("km-comparison-body");
    const allClustersEl = document.getElementById("km-all-clusters");

    if (!cluster.has_sufficient_data) {
        profileEl.textContent = "Insufficient Data";
        msgEl.className = "alert alert-warning py-2 px-3 small";
        msgEl.textContent = cluster.message;
        compBody.innerHTML = `<tr><td colspan="3" class="text-center text-muted py-3">Record at least 3 expenses to view cluster comparison.</td></tr>`;
    } else {
        profileEl.textContent = `${cluster.spending_profile} (Cluster #${cluster.cluster_id})`;
        msgEl.className = "alert alert-primary py-2 px-3 small";
        msgEl.textContent = `${cluster.message} ${cluster.description || ""}`;

        const uf = cluster.user_features || {};
        const ca = cluster.cluster_averages || {};
        const rows = [
            ["Monthly Income", uf.monthly_income, ca.monthly_income, true],
            ["Monthly Expenses", uf.monthly_expenses, ca.monthly_expenses, true],
            ["Average Transaction", uf.avg_transaction_amount, ca.avg_transaction_amount, true],
            ["Food Expenditure", uf.food_expenditure, ca.food_expenditure, true],
            ["Shopping Expenditure", uf.shopping_expenditure, ca.shopping_expenditure, true],
            ["Entertainment Expenditure", uf.entertainment_expenditure, ca.entertainment_expenditure, true],
            ["Savings Amount", uf.savings_amount, ca.savings_amount, true],
            ["Savings Rate (%)", uf.savings_percentage, ca.savings_percentage, false],
            ["Transaction Frequency", uf.transaction_frequency, ca.transaction_frequency, false],
        ];

        compBody.innerHTML = rows.map(([label, uVal, cVal, isMoney]) => `
            <tr>
                <td class="fw-medium">${label}</td>
                <td class="tabular-nums">${isMoney ? FinanceAPI.formatCurrency(uVal, sym) : (uVal ?? 0)}</td>
                <td class="tabular-nums text-muted">${isMoney ? FinanceAPI.formatCurrency(cVal, sym) : (cVal ?? 0)}</td>
            </tr>
        `).join("");

        destroyMlChart("kmChart");
        mlCharts.kmChart = new Chart(document.getElementById("chart-km-comparison"), {
            type: "bar",
            data: {
                labels: ["Monthly Income", "Monthly Expenses", "Food", "Shopping", "Entertainment", "Savings"],
                datasets: [
                    {
                        label: "Your Profile",
                        data: [
                            uf.monthly_income, uf.monthly_expenses, uf.food_expenditure,
                            uf.shopping_expenditure, uf.entertainment_expenditure, uf.savings_amount,
                        ],
                        backgroundColor: "rgba(37, 99, 235, 0.8)",
                    },
                    {
                        label: "Cluster Average",
                        data: [
                            ca.monthly_income, ca.monthly_expenses, ca.food_expenditure,
                            ca.shopping_expenditure, ca.entertainment_expenditure, ca.savings_amount,
                        ],
                        backgroundColor: "rgba(124, 58, 237, 0.55)",
                    },
                ],
            },
            options: { responsive: true, maintainAspectRatio: false },
        });
    }

    const clusters = cluster.all_clusters || [];
    if (clusters.length) {
        const sil = cluster.metrics?.silhouette_score ?? "N/A";
        allClustersEl.innerHTML = `
            <div class="small text-muted mb-2">Model Silhouette Score: <strong>${sil}</strong></div>
            <div class="row g-2">
                ${clusters.map((c) => `
                    <div class="col-md-4">
                        <div class="border rounded p-3 h-100 ${cluster.cluster_id === c.cluster_id ? "border-primary bg-light" : ""}">
                            <div class="fw-bold">${FinanceAPI.escapeHtml(c.profile_label)}</div>
                            <div class="small text-muted mb-2">${FinanceAPI.escapeHtml(c.description)}</div>
                            <div class="small">Avg Spend: <strong>${FinanceAPI.formatCurrency(c.averages.monthly_expenses, sym)}</strong></div>
                            <div class="small">Avg Savings Rate: <strong>${c.averages.savings_percentage}%</strong></div>
                        </div>
                    </div>
                `).join("")}
            </div>
        `;
    }
}
