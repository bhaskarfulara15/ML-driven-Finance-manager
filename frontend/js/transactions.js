/**
 * Unified Transactions Ledger (Income + Expenses) with Search & Multi-Filters
 */

document.addEventListener("DOMContentLoaded", async () => {
    try {
        await FinanceAPI.requireAuth();
        FinanceAPI.renderAppShell(
            "transactions",
            "All Transactions",
            "Unified searchable ledger of income and expense activity"
        );

        document.getElementById("tx-filter-form").addEventListener("submit", async (e) => {
            e.preventDefault();
            await loadTransactions();
        });

        document.getElementById("tx-reset-filters").addEventListener("click", async () => {
            document.getElementById("tx-filter-form").reset();
            await loadTransactions();
        });

        await loadTransactions();
    } catch (err) {
        FinanceAPI.showToast(err.message, "error");
    }
});

async function loadTransactions() {
    const params = new URLSearchParams();
    const fields = {
        type: "tx-type",
        search: "tx-search",
        category: "tx-category",
        start_date: "tx-start-date",
        end_date: "tx-end-date",
        min_amount: "tx-min-amount",
        max_amount: "tx-max-amount",
    };

    Object.entries(fields).forEach(([key, elId]) => {
        const val = document.getElementById(elId)?.value?.trim();
        if (val) params.set(key, val);
    });

    const queryStr = params.toString() ? `?${params.toString()}` : "";
    const res = await FinanceAPI.request(`/transactions${queryStr}`);
    const d = res.data;
    const sym = FinanceAPI.state.currencySymbol;

    document.getElementById("tx-count-badge").textContent = `${d.count} records`;
    document.getElementById("tx-total-income").textContent = FinanceAPI.formatCurrency(d.total_income, sym);
    document.getElementById("tx-total-expenses").textContent = FinanceAPI.formatCurrency(d.total_expenses, sym);

    const tbody = document.getElementById("transactions-table-body");
    if (!d.transactions.length) {
        tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted py-4">No matching transactions found.</td></tr>`;
        return;
    }

    tbody.innerHTML = d.transactions.map((tx) => {
        const isInc = tx.type === "income";
        const mlTag = tx.is_auto_categorized
            ? `<span class="badge badge-ml ms-1" title="Auto-categorized by Random Forest">ML</span>`
            : tx.is_manually_corrected
                ? `<span class="badge badge-warning-soft ms-1" title="Manually corrected">Corrected</span>`
                : "";
        return `
            <tr>
                <td>${FinanceAPI.escapeHtml(tx.date)}</td>
                <td>
                    <span class="badge ${isInc ? "badge-income" : "badge-expense"} text-uppercase">${tx.type}</span>
                </td>
                <td class="fw-medium">${FinanceAPI.escapeHtml(tx.title)}</td>
                <td>
                    <span class="badge rounded-pill text-bg-light border">${FinanceAPI.escapeHtml(tx.category)}</span>
                    ${mlTag}
                </td>
                <td>${FinanceAPI.escapeHtml(tx.payment_method || "-")}</td>
                <td class="text-end fw-semibold tabular-nums ${isInc ? "text-success" : "text-danger"}">
                    ${isInc ? "+" : "-"}${FinanceAPI.formatCurrency(tx.amount, sym)}
                </td>
            </tr>
        `;
    }).join("");
}
