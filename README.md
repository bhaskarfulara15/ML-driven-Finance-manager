# AI-Driven Personal Finance Manager

A complete, locally runnable full-stack **BCA Final-Year Academic Project** featuring a fintech-style web interface, a Python/Flask REST API, a MySQL database, and three genuine local Scikit-learn Machine Learning models.

---

## 1. Project Introduction & Problem Statement

Managing personal finances manually using spreadsheets or notes makes it difficult for students and working individuals to categorize expenses consistently, understand spending patterns, stay within monthly budgets, and anticipate upcoming expenses.

**AI-Driven Personal Finance Manager (FinSight AI)** solves this by combining structured MySQL transaction tracking with **local Machine Learning** (zero external APIs or paid cloud AI services) to automatically categorize expenses, forecast next month's expenditure, cluster spending profiles, and generate actionable rule-based financial recommendations.

---

## 2. Project Objectives & Key Features

- **User Authentication & Security**: Registration, login, logout, Werkzeug password hashing, session cookies, profile management, password change, and per-user preferences.
- **Income & Expense Management**: Full CRUD, multi-criteria search/filtering/sorting, payment methods, and unified transactions ledger.
- **Automatic Expense Categorization (Random Forest)**: Predicts category (`Food`, `Transport`, `Shopping`, `Entertainment`, `Bills`, `Education`, `Healthcare`, `Rent`, `Travel`, `Other`) with confidence scores and manual correction logging for retraining.
- **Future Monthly Expense Prediction (Linear Regression)**: Forecasts next month's estimated expenses from actual MySQL monthly aggregates with MAE, MSE, RMSE, and R² evaluation.
- **Spending Behavior Analysis (K-Means Clustering)**: Analyzes 9 monthly financial features using `StandardScaler` + K-Means to assign Low, Moderate, or High spending profiles dynamically from centroid characteristics.
- **Budget Management**: Overall and category-wise monthly budgets with live utilization progress bars and alerts at **75%**, **90%**, and **100%**.
- **Personalized Recommendation Engine**: Pure Python rule-based engine driven by actual MySQL metrics and ML outputs.
- **Financial Analytics & Dashboard**: Interactive Chart.js visualizations across daily, weekly, monthly, yearly, category, savings, and forecast views.

---

## 3. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | HTML5, CSS3, JavaScript (ES6), Bootstrap 5, Bootstrap Icons, Chart.js |
| **Backend** | Python 3.13, Flask, Flask-CORS, Werkzeug, python-dotenv |
| **Database** | MySQL 8.x (`mysql-connector-python`, parameterized SQL, `DECIMAL(12,2)`) |
| **Machine Learning** | Scikit-learn, Pandas, NumPy, Joblib (100% local) |
| **Visualization / Analysis** | Chart.js (web), Matplotlib, Seaborn, Jupyter Notebook |

**Strict Restrictions Observed:** Zero external APIs, zero third-party financial APIs, zero LLMs/cloud AI, and zero anomaly detection / Isolation Forest features.

---

## 4. System & Database Architecture

```text
+-------------------------------------------------------------------------+
| FRONTEND (frontend/*.html, css/, js/)                                   |
| Runs in browser -> Fetch REST API with session cookies -> Chart.js UI   |
+-------------------------------------------------------------------------+
                                    |
                            HTTP / JSON (REST)
                                    v
+-------------------------------------------------------------------------+
| BACKEND (backend/app.py, routes/, controllers/, services/, models/)     |
| Validation, Auth Middleware, Financial Math, Rule Recommendation Engine |
+-------------------------------------------------------------------------+
            |                                            |
  Parameterized SQL                          Joblib Model Inference
            v                                            v
+-----------------------------------+  +----------------------------------+
| MYSQL DATABASE (database/schema)  |  | LOCAL ML (ml/saved_models/*.joblib|
| 9 Tables: users, income, expenses |  | 1. Random Forest Classifier      |
| categories, budgets, predictions, |  | 2. Linear Regression             |
| ml_model_metrics, recommendations,|  | 3. K-Means Clustering            |
| user_preferences                  |  +----------------------------------+
+-----------------------------------+
```

---

## 5. Beginner-Friendly ML Explanations (For Presentation & Viva)

### Model 1: Random Forest Classifier (Automatic Expense Categorization)
- **What it does:** Reads an expense description (e.g., `"Swiggy lunch order"`) and amount (`₹450`) and predicts its category (`Food`).
- **How it works:** First, `TfidfVectorizer` converts words into numerical importance scores, while `StandardScaler` scales numeric features (`amount`, `log_amount`, description length, word count). A **Random Forest** builds an ensemble of 200 Decision Trees and combines their votes to pick the most likely category and compute a confidence score. If confidence is below `45%`, the UI prompts manual verification, and any user correction is stored for retraining.

### Model 2: Linear Regression (Future Monthly Expense Prediction)
- **What it does:** Looks at a user's past monthly expense totals stored in MySQL and estimates next month's expenditure.
- **How it works:** Fits a straight-line trend $y = mx + c$ where $x$ is the chronological month index and $y$ is total monthly expense. If fewer than **3 distinct months** of expenses exist, the system displays an informative message instead of inventing a fake forecast. Forecasts are explicitly labeled as **estimates** and evaluated with **MAE, MSE, RMSE, and R²**.

### Model 3: K-Means Clustering (Spending Behavior Analysis)
- **What it does:** Groups monthly spending behavior into profiles such as **Low Spending Profile**, **Moderate Spending Profile**, and **High Spending Profile** without pre-labeled targets (Unsupervised Learning).
- **How it works:** Combines 9 financial indicators (monthly income, monthly expenses, average transaction, food/shopping/entertainment spend, savings amount, savings %, transaction frequency), standardizes them using `StandardScaler`, evaluates cluster quality with the **Elbow Method & Silhouette Score**, and assigns labels dynamically based on each cluster's actual average spending and savings ratio.

---

## 6. Installation & Setup Instructions

### Step 1: Clone / Open Project & Create Virtual Environment
```powershell
cd AI-Driven-Personal-Finance-Manager
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```

### Step 2: Configure Environment Variables
```powershell
Copy-Item .env.example .env
```
Open `.env` and update:
- `SECRET_KEY` (a strong random hex string)
- `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME=personal_finance_ai`

### Step 3: Initialize MySQL Database
Run the Python initializer (or execute `database/schema.sql` directly in **MySQL Workbench**):
```powershell
python backend\database\init_db.py
```

### Step 4: Generate Sample Dataset & Train All 3 Local ML Models
```powershell
python ml\datasets\generate_dataset.py
python ml\training\train_expense_category.py
python ml\training\train_expense_prediction.py
python ml\training\train_spending_clusters.py
```

---

## 7. Running the Application

### Start the Flask Backend API
```powershell
python backend\app.py
```
Backend runs at `http://127.0.0.1:5000`. Verify health at `http://127.0.0.1:5000/api/health`.

### Start the Frontend Layer (Separate Server)
Open a second terminal in `frontend/`:
```powershell
cd frontend
python -m http.server 5500
```
Then open `http://127.0.0.1:5500/index.html` (or `login.html`) in your browser.
*(Note: Keep hostname consistent—use `127.0.0.1` for both frontend and backend so session cookies are sent smoothly.)*

---

## 8. Running Tests

Execute the complete automated test suite from the project root:
```powershell
python -m unittest discover -s tests -v
```

---

## 9. Troubleshooting

- **MySQL Access Denied (`1045`):** Verify `DB_USER` and `DB_PASSWORD` in `.env` and confirm MySQL Server is running.
- **CORS / Session Not Persisting in Browser:** Ensure frontend is served from `http://127.0.0.1:5500` or `http://localhost:5500` (listed in `CORS_ORIGINS` inside `.env`) and use matching `127.0.0.1` or `localhost` consistently.
- **ML Model Not Found Error:** Run the three training scripts in `ml/training/` so `.joblib` artifacts exist under `ml/saved_models/`.
- **Insufficient Data on Predictions / Clustering:** Linear Regression requires at least 3 distinct months of expenses, and K-Means requires at least 3 expense entries.
