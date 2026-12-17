/**
 * Income Management Module: Add, Edit, Delete, Search, Filter & Sort
 */

let incomeRecordsCache = [];

document.addEventListener("DOMContentLoaded", async () => {
    try {
        await FinanceAPI.requireAuth();
        FinanceAPI.renderAppShell("income", "Income Management", "Track salary, freelancing, scholarships, and other earnings");

        document.getElementById("inc-date").value = FinanceAPI.todayStr();

        document.getElementById("income-form").addEventListener("submit", handleIncomeSubmit);
        document.getElementById("inc-cancel-edit").addEventListener("click", resetIncomeForm);
        document.getElementById("income-filter-form").addEventListener("submit", async (e) => {
            e.preventDefault();
            await loadIncome();
        });
        document.getElementById("inc-filter-reset").addEventListener("click", async () => {
            document.getElementById("income-filter-form").reset();
            await loadIncome();
        });

        await loadIncome();
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
});

function resetIncomeForm() {
    document.getElementById("income-form").reset();
    document.getElementById("inc-id").value = "";
    document.getElementById("inc-date").value = FinanceAPI.todayStr();
    document.getElementById("inc-form-title").textContent = "Add New Income";
    document.getElementById("inc-submit-btn").textContent = "Save Income";
    document.getElementById("inc-cancel-edit").classList.add("d-none");
}

async function handleIncomeSubmit(e) {
    e.preventDefault();
    const editId = document.getElementById("inc-id").value;
    const payload = {
        source: document.getElementById("inc-source").value,
        amount: document.getElementById("inc-amount").value,
        income_date: document.getElementById("inc-date").value,
        description: document.getElementById("inc-description").value.trim() || null,
    };

    try {
        if (editId) {
            await FinanceAPI.request(`/income/${editId}`, { method: "PUT", body: payload });
            FinanceAPI.showToast("Income updated successfully.", "success");
        } else {
            await FinanceAPI.request("/income", { method: "POST", body: payload });
            FinanceAPI.showToast("Income added successfully.", "success");
        }
        resetIncomeForm();
        await loadIncome();
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
}

async function loadIncome() {
    const params = new URLSearchParams();
    const map = {
        search: "inc-filter-search",
        source: "inc-filter-source",
        start_date: "inc-filter-start",
        end_date: "inc-filter-end",
        sort_by: "inc-sort-by",
        sort_order: "inc-sort-order",
    };
    Object.entries(map).forEach(([k, id]) => {
        const val = document.getElementById(id)?.value?.trim();
        if (val) params.set(k, val);
    });

    const query = params.toString() ? `?${params.toString()}` : "";
    const res = await FinanceAPI.request(`/income${query}`);
    const d = res.data;
    incomeRecordsCache = d.income || [];
    const sym = FinanceAPI.state.currencySymbol;

    document.getElementById("inc-summary-total").textContent = FinanceAPI.formatCurrency(d.total_amount, sym);
    document.getElementById("inc-summary-count").textContent = d.count;

    const tbody = document.getElementById("income-table-body");
    if (!incomeRecordsCache.length) {
        tbody.innerHTML = `<tr><td colspan="5" class="text-center text-muted py-4">No income records found.</td></tr>`;
        return;
    }

    tbody.innerHTML = incomeRecordsCache.map((row) => `
        <tr>
            <td>${FinanceAPI.escapeHtml(row.income_date)}</td>
            <td><span class="badge badge-income">${FinanceAPI.escapeHtml(row.source)}</span></td>
            <td>${FinanceAPI.escapeHtml(row.description || "-")}</td>
            <td class="text-end fw-semibold text-success tabular-nums">+${FinanceAPI.formatCurrency(row.amount, sym)}</td>
            <td class="text-end">
                <button class="btn btn-sm btn-outline-primary me-1" onclick="editIncome(${row.income_id})">
                    <i class="bi bi-pencil"></i>
                </button>
                <button class="btn btn-sm btn-outline-danger" onclick="deleteIncome(${row.income_id})">
                    <i class="bi bi-trash"></i>
                </button>
            </td>
        </tr>
    `).join("");
}

function editIncome(incomeId) {
    const row = incomeRecordsCache.find((r) => r.income_id === incomeId);
    if (!row) return;
    document.getElementById("inc-id").value = row.income_id;
    document.getElementById("inc-source").value = row.source;
    document.getElementById("inc-amount").value = row.amount;
    document.getElementById("inc-date").value = row.income_date;
    document.getElementById("inc-description").value = row.description || "";
    document.getElementById("inc-form-title").textContent = "Edit Income";
    document.getElementById("inc-submit-btn").textContent = "Update Income";
    document.getElementById("inc-cancel-edit").classList.remove("d-none");
    window.scrollTo({ top: 0, behavior: "smooth" });
}

async function deleteIncome(incomeId) {
    if (!confirm("Delete this income entry?")) return;
    try {
        await FinanceAPI.request(`/income/${incomeId}`, { method: "DELETE" });
        FinanceAPI.showToast("Income deleted.", "success");
        await loadIncome();
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
}
