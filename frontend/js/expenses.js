/**
 * Expense Management Module with Random Forest Auto-Categorization
 * Displays predicted category & confidence before saving, supports manual correction.
 */

let expensesCache = [];
let lastPrediction = null;
let predictDebounceTimer = null;

document.addEventListener("DOMContentLoaded", async () => {
    try {
        await FinanceAPI.requireAuth();
        FinanceAPI.renderAppShell(
            "expenses",
            "Expense Management",
            "Add expenses with real-time Random Forest auto-categorization"
        );

        document.getElementById("exp-date").value = FinanceAPI.todayStr();

        const descEl = document.getElementById("exp-description");
        const amtEl = document.getElementById("exp-amount");
        const triggerPredict = () => {
            clearTimeout(predictDebounceTimer);
            predictDebounceTimer = setTimeout(runLiveCategoryPrediction, 350);
        };
        descEl.addEventListener("input", triggerPredict);
        amtEl.addEventListener("input", triggerPredict);
        document.getElementById("btn-predict-cat").addEventListener("click", runLiveCategoryPrediction);

        document.getElementById("expense-form").addEventListener("submit", handleExpenseSubmit);
        document.getElementById("exp-cancel-edit").addEventListener("click", resetExpenseForm);
        document.getElementById("expense-filter-form").addEventListener("submit", async (e) => {
            e.preventDefault();
            await loadExpenses();
        });
        document.getElementById("exp-filter-reset").addEventListener("click", async () => {
            document.getElementById("expense-filter-form").reset();
            await loadExpenses();
        });

        await loadExpenses();
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
});

async function runLiveCategoryPrediction() {
    const desc = document.getElementById("exp-description").value.trim();
    const amount = document.getElementById("exp-amount").value || 0;
    const box = document.getElementById("ml-prediction-box");

    if (desc.length < 2) {
        box.classList.add("d-none");
        lastPrediction = null;
        return;
    }

    const autoEnabled = FinanceAPI.state.preferences?.auto_categorize_enabled ?? true;
    if (!autoEnabled) return;

    try {
        const res = await FinanceAPI.request("/expenses/predict-category", {
            method: "POST",
            body: { description: desc, amount },
        });
        const pred = res.data;
        lastPrediction = pred;

        box.classList.remove("d-none");
        const badgeEl = document.getElementById("ml-pred-category");
        const confEl = document.getElementById("ml-pred-confidence");
        const msgEl = document.getElementById("ml-pred-msg");
        const catSelect = document.getElementById("exp-category");

        badgeEl.textContent = pred.predicted_category;
        confEl.textContent = `${pred.confidence_percent ?? Math.round((pred.confidence || 0) * 100)}% confidence`;
        msgEl.textContent = pred.message || "";

        if (pred.low_confidence || pred.requires_manual_selection) {
            box.className = "alert alert-warning py-2 px-3 small mb-3";
        } else {
            box.className = "alert alert-primary py-2 px-3 small mb-3";
            // Pre-select predicted category only when adding (not overwriting manual edit)
            if (!document.getElementById("exp-id").value) {
                catSelect.value = pred.predicted_category;
            }
        }
    } catch (_) {
        // Non-blocking fallback: manual category selection remains available
    }
}

function resetExpenseForm() {
    document.getElementById("expense-form").reset();
    document.getElementById("exp-id").value = "";
    document.getElementById("exp-date").value = FinanceAPI.todayStr();
    document.getElementById("exp-form-title").textContent = "Add New Expense";
    document.getElementById("exp-submit-btn").textContent = "Save Expense";
    document.getElementById("exp-cancel-edit").classList.add("d-none");
    document.getElementById("ml-prediction-box").classList.add("d-none");
    lastPrediction = null;
}

async function handleExpenseSubmit(e) {
    e.preventDefault();
    const editId = document.getElementById("exp-id").value;
    const selectedCategory = document.getElementById("exp-category").value;

    const payload = {
        description: document.getElementById("exp-description").value.trim(),
        amount: document.getElementById("exp-amount").value,
        expense_date: document.getElementById("exp-date").value,
        category_name: selectedCategory,
        payment_method: document.getElementById("exp-payment").value,
        notes: document.getElementById("exp-notes").value.trim() || null,
    };

    if (lastPrediction && lastPrediction.model_available) {
        payload.predicted_category = lastPrediction.predicted_category;
        payload.prediction_confidence = lastPrediction.confidence;
    }

    try {
        if (editId) {
            await FinanceAPI.request(`/expenses/${editId}`, { method: "PUT", body: payload });
            FinanceAPI.showToast("Expense updated successfully.", "success");
        } else {
            await FinanceAPI.request("/expenses", { method: "POST", body: payload });
            FinanceAPI.showToast("Expense saved successfully.", "success");
        }
        resetExpenseForm();
        await loadExpenses();
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
}

async function loadExpenses() {
    const params = new URLSearchParams();
    const map = {
        search: "exp-filter-search",
        category: "exp-filter-category",
        payment_method: "exp-filter-payment",
        start_date: "exp-filter-start",
        end_date: "exp-filter-end",
        min_amount: "exp-filter-min",
        max_amount: "exp-filter-max",
        sort_by: "exp-sort-by",
        sort_order: "exp-sort-order",
    };
    Object.entries(map).forEach(([k, id]) => {
        const val = document.getElementById(id)?.value?.trim();
        if (val) params.set(k, val);
    });

    const query = params.toString() ? `?${params.toString()}` : "";
    const res = await FinanceAPI.request(`/expenses${query}`);
    const d = res.data;
    expensesCache = d.expenses || [];
    const sym = FinanceAPI.state.currencySymbol;

    document.getElementById("exp-summary-total").textContent = FinanceAPI.formatCurrency(d.total_amount, sym);
    document.getElementById("exp-summary-count").textContent = d.count;

    const tbody = document.getElementById("expenses-table-body");
    if (!expensesCache.length) {
        tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-4">No expenses match your filters.</td></tr>`;
        return;
    }

    tbody.innerHTML = expensesCache.map((row) => {
        let mlBadge = "";
        if (row.is_auto_categorized) {
            const pct = row.prediction_confidence ? `${Math.round(row.prediction_confidence * 100)}%` : "";
            mlBadge = `<span class="badge badge-ml ms-1">ML ${pct}</span>`;
        } else if (row.is_manually_corrected) {
            mlBadge = `<span class="badge badge-warning-soft ms-1" title="Predicted: ${FinanceAPI.escapeHtml(row.predicted_category || "")}">Corrected</span>`;
        }
        return `
            <tr>
                <td>${FinanceAPI.escapeHtml(row.expense_date)}</td>
                <td>
                    <div class="fw-medium">${FinanceAPI.escapeHtml(row.description)}</div>
                    ${row.notes ? `<small class="text-muted">${FinanceAPI.escapeHtml(row.notes)}</small>` : ""}
                </td>
                <td>
                    <span class="badge rounded-pill text-bg-light border">${FinanceAPI.escapeHtml(row.category_name)}</span>
                    ${mlBadge}
                </td>
                <td>${FinanceAPI.escapeHtml(row.payment_method)}</td>
                <td class="text-end fw-semibold text-danger tabular-nums">-${FinanceAPI.formatCurrency(row.amount, sym)}</td>
                <td class="text-end">
                    <button class="btn btn-sm btn-outline-primary me-1" onclick="editExpense(${row.expense_id})">
                        <i class="bi bi-pencil"></i>
                    </button>
                    <button class="btn btn-sm btn-outline-danger" onclick="deleteExpense(${row.expense_id})">
                        <i class="bi bi-trash"></i>
                    </button>
                </td>
            </tr>
        `;
    }).join("");
}

function editExpense(expenseId) {
    const row = expensesCache.find((r) => r.expense_id === expenseId);
    if (!row) return;
    document.getElementById("exp-id").value = row.expense_id;
    document.getElementById("exp-description").value = row.description;
    document.getElementById("exp-amount").value = row.amount;
    document.getElementById("exp-date").value = row.expense_date;
    document.getElementById("exp-category").value = row.category_name;
    document.getElementById("exp-payment").value = row.payment_method;
    document.getElementById("exp-notes").value = row.notes || "";
    document.getElementById("exp-form-title").textContent = "Edit Expense";
    document.getElementById("exp-submit-btn").textContent = "Update Expense";
    document.getElementById("exp-cancel-edit").classList.remove("d-none");
    window.scrollTo({ top: 0, behavior: "smooth" });
}

async function deleteExpense(expenseId) {
    if (!confirm("Delete this expense record?")) return;
    try {
        await FinanceAPI.request(`/expenses/${expenseId}`, { method: "DELETE" });
        FinanceAPI.showToast("Expense deleted.", "success");
        await loadExpenses();
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
}
