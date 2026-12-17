-- ==============================================================================
-- AI-DRIVEN PERSONAL FINANCE MANAGER
-- MySQL Database Schema Script (schema.sql)
-- ==============================================================================
-- Engine: InnoDB | Charset: utf8mb4 | Money fields: DECIMAL(12, 2)
-- Note: Contains the 9 core tables required by the architecture.
-- ==============================================================================

CREATE DATABASE IF NOT EXISTS personal_finance_ai
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE personal_finance_ai;

-- ------------------------------------------------------------------------------
-- 1. USERS TABLE
-- Stores registered user profiles and hashed credentials.
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    user_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    phone VARCHAR(20) NULL,
    occupation VARCHAR(100) NULL,
    monthly_income_target DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_login_at TIMESTAMP NULL DEFAULT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT chk_users_income_target CHECK (monthly_income_target >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------------------------
-- 2. CATEGORIES TABLE
-- Master lookup table for supported Expense and Income categories.
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS categories (
    category_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(60) NOT NULL,
    category_type ENUM('expense', 'income') NOT NULL,
    description VARCHAR(255) NULL,
    icon VARCHAR(50) NULL,
    color_hex VARCHAR(7) NULL,
    is_system BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_category_name_type UNIQUE (name, category_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------------------------
-- 3. INCOME TABLE
-- User-specific income entries across supported sources.
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS income (
    income_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL,
    category_id INT UNSIGNED NULL,
    source VARCHAR(60) NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    income_date DATE NOT NULL,
    description VARCHAR(255) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_income_amount CHECK (amount > 0),
    CONSTRAINT fk_income_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_income_category FOREIGN KEY (category_id)
        REFERENCES categories(category_id) ON DELETE SET NULL,
    INDEX idx_income_user_date (user_id, income_date),
    INDEX idx_income_user_source (user_id, source)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------------------------
-- 4. EXPENSES TABLE
-- User-specific expenses + Random Forest categorization & correction metadata.
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS expenses (
    expense_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL,
    category_id INT UNSIGNED NULL,
    description VARCHAR(255) NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    expense_date DATE NOT NULL,
    category_name VARCHAR(60) NOT NULL,
    payment_method ENUM('Cash', 'UPI', 'Debit Card', 'Credit Card', 'Net Banking', 'Wallet', 'Other')
        NOT NULL DEFAULT 'UPI',
    notes TEXT NULL,
    predicted_category VARCHAR(60) NULL,
    prediction_confidence DECIMAL(5, 4) NULL,
    is_auto_categorized BOOLEAN NOT NULL DEFAULT FALSE,
    is_manually_corrected BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_expense_amount CHECK (amount > 0),
    CONSTRAINT chk_prediction_confidence CHECK (
        prediction_confidence IS NULL OR (prediction_confidence >= 0 AND prediction_confidence <= 1)
    ),
    CONSTRAINT fk_expenses_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_expenses_category FOREIGN KEY (category_id)
        REFERENCES categories(category_id) ON DELETE SET NULL,
    INDEX idx_expenses_user_date (user_id, expense_date),
    INDEX idx_expenses_user_category (user_id, category_name),
    INDEX idx_expenses_corrected (user_id, is_manually_corrected)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------------------------
-- 5. BUDGETS TABLE
-- Monthly overall ('Overall') and category-wise user budgets with alert flags.
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS budgets (
    budget_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL,
    category_id INT UNSIGNED NULL,
    category_name VARCHAR(60) NOT NULL DEFAULT 'Overall',
    budget_month CHAR(7) NOT NULL,
    budget_amount DECIMAL(12, 2) NOT NULL,
    alert_75_sent BOOLEAN NOT NULL DEFAULT FALSE,
    alert_90_sent BOOLEAN NOT NULL DEFAULT FALSE,
    alert_100_sent BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_budget_amount CHECK (budget_amount > 0),
    CONSTRAINT uq_user_month_category UNIQUE (user_id, budget_month, category_name),
    CONSTRAINT fk_budgets_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_budgets_category FOREIGN KEY (category_id)
        REFERENCES categories(category_id) ON DELETE SET NULL,
    INDEX idx_budgets_user_month (user_id, budget_month)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------------------------
-- 6. PREDICTIONS TABLE
-- Stores Linear Regression expense forecasts and K-Means spending profiles.
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS predictions (
    prediction_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL,
    model_name ENUM('linear_regression', 'kmeans') NOT NULL,
    target_month CHAR(7) NOT NULL,
    predicted_amount DECIMAL(12, 2) NULL,
    cluster_id INT NULL,
    cluster_label VARCHAR(100) NULL,
    historical_months_count INT UNSIGNED NOT NULL DEFAULT 0,
    is_estimate BOOLEAN NOT NULL DEFAULT TRUE,
    details_json JSON NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_predicted_amount CHECK (predicted_amount IS NULL OR predicted_amount >= 0),
    CONSTRAINT fk_predictions_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE,
    INDEX idx_predictions_user_model_month (user_id, model_name, target_month)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------------------------
-- 7. ML MODEL METRICS TABLE
-- Stores evaluation metrics for the three core ML models.
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ml_model_metrics (
    metric_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NULL,
    model_name ENUM('random_forest', 'linear_regression', 'kmeans') NOT NULL,
    model_version VARCHAR(40) NOT NULL DEFAULT '1.0.0',
    accuracy DECIMAL(6, 4) NULL,
    precision_score DECIMAL(6, 4) NULL,
    recall_score DECIMAL(6, 4) NULL,
    f1_score DECIMAL(6, 4) NULL,
    mae DECIMAL(12, 4) NULL,
    mse DECIMAL(16, 4) NULL,
    rmse DECIMAL(12, 4) NULL,
    r2_score DECIMAL(8, 4) NULL,
    silhouette_score DECIMAL(6, 4) NULL,
    inertia DECIMAL(16, 4) NULL,
    sample_count INT UNSIGNED NOT NULL DEFAULT 0,
    extra_metrics JSON NULL,
    trained_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_metrics_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE,
    INDEX idx_metrics_model_trained (model_name, trained_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------------------------
-- 8. RECOMMENDATIONS TABLE
-- Stores dynamically generated rule-based personalized financial insights.
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS recommendations (
    recommendation_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL,
    category_id INT UNSIGNED NULL,
    recommendation_type VARCHAR(60) NOT NULL,
    title VARCHAR(150) NOT NULL,
    message TEXT NOT NULL,
    priority ENUM('low', 'medium', 'high') NOT NULL DEFAULT 'medium',
    reference_month CHAR(7) NULL,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    is_dismissed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_recommendations_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_recommendations_category FOREIGN KEY (category_id)
        REFERENCES categories(category_id) ON DELETE SET NULL,
    INDEX idx_rec_user_month (user_id, reference_month, is_dismissed)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------------------------
-- 9. USER PREFERENCES TABLE
-- Stores per-user settings, currency, savings goal, and alert thresholds.
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS user_preferences (
    preference_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL,
    currency_symbol VARCHAR(10) NOT NULL DEFAULT '₹',
    currency_code VARCHAR(10) NOT NULL DEFAULT 'INR',
    monthly_savings_goal DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    budget_alert_75 BOOLEAN NOT NULL DEFAULT TRUE,
    budget_alert_90 BOOLEAN NOT NULL DEFAULT TRUE,
    budget_alert_100 BOOLEAN NOT NULL DEFAULT TRUE,
    auto_categorize_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    theme ENUM('light', 'dark') NOT NULL DEFAULT 'light',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_user_preferences_user UNIQUE (user_id),
    CONSTRAINT chk_pref_savings_goal CHECK (monthly_savings_goal >= 0),
    CONSTRAINT fk_preferences_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ------------------------------------------------------------------------------
-- SEED DEFAULT CATEGORIES (Idempotent)
-- ------------------------------------------------------------------------------
INSERT INTO categories (name, category_type, description, icon, color_hex, is_system)
VALUES
    ('Food', 'expense', 'Groceries, dining out, cafes, and food delivery', 'bi-cup-hot', '#ef4444', TRUE),
    ('Transport', 'expense', 'Fuel, metro, bus, cab, auto, and local commute', 'bi-car-front', '#f97316', TRUE),
    ('Shopping', 'expense', 'Clothing, electronics, online retail, and personal items', 'bi-bag', '#8b5cf6', TRUE),
    ('Entertainment', 'expense', 'Movies, streaming, games, concerts, and leisure', 'bi-film', '#ec4899', TRUE),
    ('Bills', 'expense', 'Electricity, internet, mobile recharge, gas, and utilities', 'bi-receipt', '#eab308', TRUE),
    ('Education', 'expense', 'Tuition fees, books, courses, and study materials', 'bi-book', '#3b82f6', TRUE),
    ('Healthcare', 'expense', 'Medicines, doctor visits, lab tests, and health insurance', 'bi-heart-pulse', '#10b981', TRUE),
    ('Rent', 'expense', 'House rent, hostel fees, and maintenance charges', 'bi-house-door', '#6366f1', TRUE),
    ('Travel', 'expense', 'Flights, trains, hotels, and vacation trips', 'bi-airplane', '#06b6d4', TRUE),
    ('Other', 'expense', 'Miscellaneous uncategorized expenses', 'bi-three-dots', '#64748b', TRUE),
    ('Salary', 'income', 'Monthly salary, wages, and bonuses', 'bi-briefcase', '#16a34a', TRUE),
    ('Freelancing', 'income', 'Client projects, consulting, and gig work', 'bi-laptop', '#0ea5e9', TRUE),
    ('Business', 'income', 'Business revenue and self-employment profits', 'bi-shop', '#22c55e', TRUE),
    ('Scholarship', 'income', 'Academic grants, fellowships, and stipends', 'bi-mortarboard', '#14b8a6', TRUE),
    ('Investments', 'income', 'Dividends, interest, mutual funds, and capital gains', 'bi-graph-up-arrow', '#10b981', TRUE),
    ('Other', 'income', 'Gifts, refunds, and miscellaneous income', 'bi-cash-coin', '#64748b', TRUE)
ON DUPLICATE KEY UPDATE
    description = VALUES(description),
    icon = VALUES(icon),
    color_hex = VALUES(color_hex);
