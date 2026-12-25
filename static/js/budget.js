const categorySelect = document.getElementById("expense-category");
const customCategory = document.getElementById("custom-category");
const DEFAULT_CATEGORIES = Array.from(categorySelect.options, o => o.value).filter(Boolean);
function toggleCustom() {
    const custom = categorySelect.value === "";
    customCategory.hidden = customCategory.disabled = !custom;
    customCategory.required = custom;
    if (custom) customCategory.focus();
}
categorySelect.addEventListener("change", toggleCustom);

function showBudgetError(error) {
    const banner = document.getElementById(
        budgetModal.classList.contains("open") ? "modal-error" : "budget-error"
    );
    banner.hidden = false;
    banner.textContent = error instanceof TypeError ? "Connection lost. Refresh before retrying." : error.message;
    banner.scrollIntoView({block:"nearest"});
}

const MAX_DISPLAY_CATEGORIES = 5;

// ---------- State ----------

let budget = 0;
let expenses = [];

// ---------- Elements ----------

const budgetAmount =
    document.getElementById("budget-amount");

const budgetMonth =
    document.getElementById("budget-month");

const spentAmount =
    document.getElementById("spent-amount");

const remainingAmount =
    document.getElementById("remaining-amount");

const remainingMessage =
    document.getElementById("remaining-message");

const budgetPercentage =
    document.getElementById("budget-percentage");

const progressBar =
    document.getElementById("budget-progress-bar");

const topCategory =
    document.getElementById("top-category");

const topCategoryAmount =
    document.getElementById("top-category-amount");

const dailyAverage =
    document.getElementById("daily-average");

const projectedSpending =
    document.getElementById("projected-spending");

const dailyBudgetLeft =
    document.getElementById("daily-budget-left");

const categoryList =
    document.getElementById("category-list");

const expenseList =
    document.getElementById("expense-list");

// ---------- Helpers ----------

function formatCurrency(amount) {
    return `₹${Number(amount).toLocaleString("en-IN", {
        maximumFractionDigits: 2
    })}`;
}

async function loadBudgetData() {

    const response =
        await apiFetch("/budget/data");

    if (!response.ok) {
        throw new Error("Failed to load budget data.");
    }

    const data =
        await response.json();

    for (const name of data.saved_categories) {
        if (!Array.from(categorySelect.options).some(o => o.value === name)) {
            categorySelect.add(new Option(name, name), categorySelect.options.length - 1);
        }
    }
    budget = Number(data.budget);
    expenses = data.expenses || [];

    return data;
}

// ---------- Budget Overview ----------

function updateOverview(data) {

    const spent =
        Number(data.spent);

    const remaining =
        Number(data.remaining);

    const percentage =
        Number(data.percentage);

    budgetAmount.textContent =
        formatCurrency(budget);

    budgetMonth.textContent =
        data.month_name;

    spentAmount.textContent =
        `${formatCurrency(spent)} spent`;

    budgetPercentage.textContent =
        `${percentage}%`;

    progressBar.style.width =
        `${Math.min(percentage, 100)}%`;


    if (remaining < 0) {

        remainingAmount.textContent =
            `-${formatCurrency(Math.abs(remaining))}`;

        remainingMessage.textContent =
            "You've gone over your budget.";

    } else {

        remainingAmount.textContent =
            formatCurrency(remaining);

        remainingMessage.textContent =
            "You're within your budget.";

    }


    // Top spending category

    if (data.top_category) {

        topCategory.textContent =
            data.top_category;

        topCategoryAmount.textContent =
            `${formatCurrency(
                data.top_category_amount
            )} this month`;

    } else {

        topCategory.textContent =
            "—";

        topCategoryAmount.textContent =
            "No expenses yet";

    }

}

// ---------- Spending Insights ----------

function updateInsights(data) {

    dailyAverage.textContent =
        formatCurrency(data.daily_average);

    projectedSpending.textContent =
        formatCurrency(data.projected_spending);

    dailyBudgetLeft.textContent =
        formatCurrency(data.daily_budget_left);

}

// ---------- Categories ----------

function renderCategories(data) {

    categoryList.innerHTML = "";

    // Actual categories, already sorted by
    // spending amount by the backend.

    const usedCategories =
        data.categories || [];


    const displayCategories =
        usedCategories
            .map(item => item.category);

    // Fill remaining slots with defaults

    for (const category of DEFAULT_CATEGORIES) {

        if (
            displayCategories.length >=
            MAX_DISPLAY_CATEGORIES
        ) {
            break;
        }

        if (!displayCategories.includes(category)) {
            displayCategories.push(category);
        }

    }

    const categories =
        displayCategories.slice(
            0,
            MAX_DISPLAY_CATEGORIES
        );

    const categoryAmounts = Object.create(null);

    usedCategories.forEach(item => {

        categoryAmounts[item.category] =
            Number(item.amount);

    });

    const maxAmount =
        Math.max(
            ...categories.map(
                category =>
                    categoryAmounts[category] || 0
            ),
            1
        );

    categories.forEach(category => {

        const amount =
            categoryAmounts[category] || 0;

        const percentage =
            amount > 0
                ? (amount / maxAmount) * 100
                : 0;

        const categoryElement =
            document.createElement("div");

        categoryElement.className =
            "category";

        categoryElement.innerHTML = `
            <div class="category-info">
                <span></span>
                <span>${formatCurrency(amount)}</span>
            </div>

            <div class="category-bar">
                <div style="width:${percentage}%"></div>
            </div>
        `;

        categoryElement.querySelector("span").textContent = category;
        categoryList.appendChild(
            categoryElement
        );

    });

}

// ---------- Expenses ----------

function renderExpenses() {

    expenseList.innerHTML = "";


    if (expenses.length === 0) {

        expenseList.innerHTML = `
            <p class="empty-state">
                No expenses recorded yet.
            </p>
        `;

        return;
    }

    expenses.forEach(expense => {

        const expenseElement =
            document.createElement("div");


        expenseElement.className =
            "expense-item";


        expenseElement.innerHTML = `
            <div class="expense-info">

                <strong></strong>
                <span></span>

            </div>

            <div class="expense-actions">

                <strong>
                    ${formatCurrency(expense.amount)}
                </strong>

                <button
                    type="button"
                    class="delete-expense"
                    data-id="${expense.id}"
                >
                    ×
                </button>

            </div>
        `;

        expenseElement.querySelector(".expense-info strong").textContent = expense.description;
        expenseElement.querySelector(".expense-info span").textContent = expense.category + " · " + expense.date;
        expenseList.appendChild(
            expenseElement
        );

    });

    document
        .querySelectorAll(".delete-expense")
        .forEach(button => {

            button.addEventListener(
                "click",
                async () => {

                    const id =
                        Number(button.dataset.id);


                    try {

                        const response =
                            await apiFetch(
                                `/budget/expense/${id}`,
                                {
                                    method: "DELETE"
                                }
                            );


                        if (!response.ok) {
                            throw new Error(
                                "Failed to delete expense."
                            );
                        }


                        await render();

                    } catch (error) {

                        showBudgetError(error);

                    }

                }
            );

        });

}

// ---------- Add Expense ----------

document
    .getElementById("expense-form")
    .addEventListener(
        "submit",
        async event => {

            event.preventDefault();

            const description =
                document
                    .getElementById(
                        "expense-description"
                    )
                    .value
                    .trim();

            const amount =
                Number(
                    document
                        .getElementById(
                            "expense-amount"
                        )
                        .value
                );

            const category = categorySelect.value || customCategory.value.trim();
            if (!category) return showBudgetError(new Error("Enter a category name."));

            const date =
                document
                    .getElementById(
                        "expense-date"
                    )
                    .value;

            if (
                !description ||
                amount <= 0 ||
                !date
            ) {
                return showBudgetError(new Error("Enter a description, positive amount and date."));
            }

            const submit = event.target.querySelector('[type="submit"]');
            if (submit.disabled) return;
            submit.disabled = true;
            try {
                const response =
                    await apiFetch(
                        "/budget/expense",
                        {
                            method: "POST",

                            headers: {
                                "Content-Type":
                                    "application/json"
                            },

                            body: JSON.stringify({
                                description,
                                amount,
                                category,
                                date
                            })
                        }
                    );

                if (!response.ok) {
                    throw new Error((await response.json()).error || "Failed to add expense.");
                }

                event.target.reset();
                toggleCustom();

                setDefaultDate();

                await render();

            } catch (error) {
                showBudgetError(error);
            } finally {
                submit.disabled = false;
            }

        }
    );

// ---------- Budget Editing ----------

const budgetModal =
    document.getElementById(
        "budget-modal"
    );

document
    .getElementById("edit-budget-btn")
    .addEventListener(
        "click",
        () => {

            document
                .getElementById("new-budget")
                .value = budget;

            document.getElementById("modal-error").hidden = true;
            budgetModal.classList.add(
                "open"
            );

        }
    );

document
    .getElementById("close-budget-modal")
    .addEventListener(
        "click",
        () => {
            budgetModal.classList.remove(
                "open"
            );
        }
    );

document
    .getElementById("budget-form")
    .addEventListener(
        "submit",
        async event => {
            event.preventDefault();

            const newBudget =
                Number(
                    document
                        .getElementById(
                            "new-budget"
                        )
                        .value
                );

            if (newBudget <= 0) {
                return;
            }

            try {
                const response =
                    await apiFetch(
                        "/budget",
                        {
                            method: "POST",
                            headers: {
                                "Content-Type":
                                    "application/json"
                            },
                            body: JSON.stringify({
                                amount: newBudget
                            })
                        }
                    );

                if (!response.ok) {
                    throw new Error(
                        "Failed to update budget."
                    );
                }

                budgetModal.classList.remove(
                    "open"
                );

                await render();

            } catch (error) {
                showBudgetError(error);
            }

        }
    );

// ---------- Date ----------

function setDefaultDate() {

    const dateInput =
        document.getElementById(
            "expense-date"
        );

    const today =
        new Date();

    const localDate =
        new Date(
            today.getTime() -
            today.getTimezoneOffset() * 60000
        )
        .toISOString()
        .split("T")[0];

    dateInput.value =
        localDate;
}

// ---------- Render ----------

async function render() {

    document.getElementById("budget-error").hidden = true;
    try {

        const data =
            await loadBudgetData();

        updateOverview(data);

        updateInsights(data);

        renderCategories(data);

        renderExpenses();

    } catch (error) {
        showBudgetError(error);

    }

}

setDefaultDate();

render();
