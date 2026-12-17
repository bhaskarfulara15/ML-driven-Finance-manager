"""Generate realistic initial sample datasets for local ML model training.

Clearly distinguishes:
1. Initial synthetic sample training data (`transactions.csv`, `spending_profiles.csv`).
2. Actual user financial records stored in MySQL (`income`, `expenses` tables).
3. User-corrected expense categories stored in MySQL (`is_manually_corrected = TRUE`).
"""

from datetime import date, timedelta
from pathlib import Path
import random
import sys

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DATASETS_DIR = Path(__file__).resolve().parent
TRANSACTIONS_CSV = DATASETS_DIR / "transactions.csv"
PROFILES_CSV = DATASETS_DIR / "spending_profiles.csv"

CATEGORY_TEMPLATES = {
    "Food": [
        ("Swiggy food order", 180, 750),
        ("Zomato dinner delivery", 220, 850),
        ("Dominos pizza meal", 300, 900),
        ("Starbucks coffee and snack", 250, 650),
        ("BigBasket weekly groceries", 600, 2800),
        ("DMart supermarket groceries", 750, 3200),
        ("Local vegetable and dairy shop", 120, 600),
        ("Haldirams lunch thali", 180, 520),
        ("Cafe Coffee Day espresso", 160, 420),
        ("Blinkit instant grocery delivery", 190, 950),
        ("Bakery breakfast bread and eggs", 90, 350),
        ("College canteen lunch", 60, 220),
    ],
    "Transport": [
        ("Uber cab ride to office", 120, 550),
        ("Ola auto rickshaw trip", 70, 280),
        ("Metro smart card recharge", 200, 1000),
        ("IndianOil petrol fuel refill", 400, 2400),
        ("HPCL bike petrol tank", 250, 1100),
        ("Rapido bike taxi commute", 45, 180),
        ("City bus monthly pass", 350, 900),
        ("FASTag highway toll recharge", 200, 800),
        ("Auto fare to railway station", 80, 250),
        ("Car parking fee at mall", 50, 180),
    ],
    "Shopping": [
        ("Amazon online electronics shopping", 499, 6500),
        ("Flipkart fashion apparel order", 599, 3800),
        ("Myntra casual shirts and jeans", 799, 4200),
        ("Ajio footwear and sneakers", 899, 3500),
        ("Reliance Trends clothing store", 700, 3200),
        ("Decathlon sports accessories", 550, 2900),
        ("Croma USB cable and charger", 399, 2200),
        ("Nykaa skincare and cosmetics", 450, 2400),
        ("IKEA home organizer items", 650, 3600),
        ("Zudio weekend clothing haul", 499, 2100),
    ],
    "Entertainment": [
        ("Netflix monthly subscription", 199, 649),
        ("Spotify premium music plan", 119, 199),
        ("BookMyShow movie tickets PVR", 350, 1200),
        ("Amazon Prime Video renewal", 299, 1499),
        ("INOX multiplex cinema popcorn", 400, 1100),
        ("Steam PC game purchase", 450, 2500),
        ("Bowling alley weekend outing", 600, 1800),
        ("Concert live event pass", 999, 3500),
        ("Disney Hotstar annual pack", 499, 1499),
        ("PlayStation Store subscription", 499, 1200),
    ],
    "Bills": [
        ("BESCOM electricity bill payment", 650, 3200),
        ("JioFiber broadband wifi bill", 599, 1199),
        ("Airtel prepaid mobile recharge", 239, 799),
        ("Indane LPG cooking gas cylinder", 850, 1150),
        ("Municipal water supply bill", 250, 750),
        ("Tata Power monthly electricity", 800, 3400),
        ("ACT Fibernet internet bill", 700, 1299),
        ("Vi postpaid phone bill", 399, 899),
        ("DTH cable TV recharge", 250, 550),
        ("Society maintenance utility bill", 1000, 2500),
    ],
    "Education": [
        ("Udemy Python data science course", 449, 1499),
        ("Coursera specialization fee", 1500, 4200),
        ("College semester exam fee", 1200, 5500),
        ("Academic textbooks and notebooks", 350, 1800),
        ("Crossword programming reference book", 450, 1400),
        ("Workshop registration coding bootcamp", 500, 2500),
        ("Stationery pens printouts binding", 120, 600),
        ("Online certification exam voucher", 1800, 4800),
        ("Library membership annual renewal", 300, 900),
        ("Coaching class monthly tuition", 1500, 4500),
    ],
    "Healthcare": [
        ("Apollo Pharmacy medicines", 180, 1400),
        ("1mg online medicine order", 250, 1600),
        ("Doctor consultation clinic fee", 400, 1200),
        ("Pathology blood test lab", 500, 2400),
        ("Dental checkup and cleaning", 600, 2200),
        ("MedPlus vitamin supplements", 220, 950),
        ("Eye clinic optician checkup", 500, 2800),
        ("Health insurance monthly premium", 950, 3200),
        ("Physiotherapy clinic session", 500, 1500),
        ("Hospital diagnostic scan", 1000, 3800),
    ],
    "Rent": [
        ("Monthly house rent transfer", 8000, 22000),
        ("PG hostel monthly accommodation", 5500, 12500),
        ("Apartment flat rent payment", 10000, 26000),
        ("Landlord UPI monthly rent", 7500, 18000),
        ("Shared room rent contribution", 4500, 10000),
        ("Society apartment maintenance rent", 6000, 15000),
        ("Hostel mess and room rent", 5000, 11000),
        ("1BHK monthly lease rent", 9000, 20000),
    ],
    "Travel": [
        ("IndiGo flight ticket booking", 2800, 9500),
        ("IRCTC train ticket reservation", 450, 2600),
        ("MakeMyTrip hotel room stay", 1800, 7500),
        ("RedBus intercity sleeper bus", 550, 1900),
        ("OYO weekend trip hotel", 1200, 3800),
        ("Goibibo holiday flight fare", 3200, 8900),
        ("Airport shuttle cab transfer", 450, 1400),
        ("Vistara domestic airfare", 3500, 10500),
        ("Resort weekend travel booking", 2500, 8000),
    ],
    "Other": [
        ("ATM cash withdrawal miscellaneous", 500, 2500),
        ("Birthday gift for friend", 350, 1800),
        ("Charity donation online transfer", 200, 1500),
        ("Courier parcel shipping charge", 120, 550),
        ("Haircut salon grooming service", 180, 750),
        ("Dry cleaning laundry service", 150, 600),
        ("Household hardware repair misc", 250, 1400),
        ("Bank locker annual service charge", 500, 1500),
    ],
}

MONTH_TREND_MULTIPLIERS = [0.88, 0.91, 0.94, 0.97, 1.00, 1.03, 1.05, 1.08, 1.11, 1.13, 1.16, 1.20]


def generate_transactions_dataset(
    output_path: Path = TRANSACTIONS_CSV,
    rows_per_category: int = 168,
    seed: int = 42,
) -> pd.DataFrame:
    """Create a balanced labeled expense dataset across 12 months for Random Forest & Linear Regression."""
    rng = random.Random(seed)
    records: list[dict[str, object]] = []

    for category, templates in CATEGORY_TEMPLATES.items():
        for idx in range(rows_per_category):
            month_offset = idx % 12
            desc_template, min_amt, max_amt = rng.choice(templates)
            day_of_month = rng.randint(1, 28)
            tx_date = date(2025, month_offset + 1, day_of_month)
            multiplier = MONTH_TREND_MULTIPLIERS[month_offset]
            midpoint = (min_amt + max_amt) / 2.0
            # Keep category amounts realistic while avoiding artificial month-to-month sawtooth noise
            raw_amt = rng.uniform(midpoint * 0.85, midpoint * 1.15) * multiplier
            amount = round(raw_amt, 2)

            # Add realistic phrasing variation and occasional generic descriptions
            suffix = rng.choice(["", " UPI", " online", " payment", " bill", " India", " order"])
            if rng.random() < 0.08:
                # Realistic slightly noisier merchant shorthand so classifier is tested honestly
                words = desc_template.split()
                base_phrase = " ".join(words[:2]) if len(words) >= 2 else desc_template
                description = f"{base_phrase}{suffix}".strip()
            else:
                description = f"{desc_template}{suffix}".strip()

            records.append(
                {
                    "transaction_date": tx_date.isoformat(),
                    "description": description,
                    "amount": amount,
                    "category": category,
                }
            )

    df = pd.DataFrame(records).sample(frac=1.0, random_state=seed).reset_index(drop=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    return df


def generate_spending_profiles_dataset(
    output_path: Path = PROFILES_CSV,
    samples_per_cluster: int = 80,
    seed: int = 42,
) -> pd.DataFrame:
    """Create realistic monthly user spending behavior profiles for K-Means training."""
    np_rng = np.random.default_rng(seed)
    rows: list[dict[str, float | int]] = []

    # Three realistic behavioral archetypes (Low, Moderate, High spending relative to income)
    archetypes = [
        # (income_mean, income_std, expense_ratio_mean, food_share, shop_share, ent_share, freq_mean)
        (42000, 3500, 0.34, 0.22, 0.10, 0.05, 18),  # Frugal / Low spender
        (48000, 4000, 0.62, 0.26, 0.20, 0.11, 34),  # Balanced / Moderate spender
        (56000, 4500, 0.89, 0.25, 0.30, 0.17, 52),  # Heavy / High spender
    ]

    profile_id = 1
    for income_mean, income_std, exp_ratio, food_sh, shop_sh, ent_sh, freq_mean in archetypes:
        for _ in range(samples_per_cluster):
            monthly_income = float(np.clip(np_rng.normal(income_mean, income_std), 18000, 120000))
            ratio = float(np.clip(np_rng.normal(exp_ratio, 0.035), 0.22, 0.98))
            monthly_expenses = round(monthly_income * ratio, 2)
            tx_freq = int(np.clip(np_rng.normal(freq_mean, 3), 8, 85))
            avg_tx = round(monthly_expenses / tx_freq, 2)

            food_exp = round(monthly_expenses * float(np.clip(np_rng.normal(food_sh, 0.04), 0.10, 0.45)), 2)
            shop_exp = round(monthly_expenses * float(np.clip(np_rng.normal(shop_sh, 0.05), 0.05, 0.45)), 2)
            ent_exp = round(monthly_expenses * float(np.clip(np_rng.normal(ent_sh, 0.03), 0.02, 0.30)), 2)
            savings_amount = round(monthly_income - monthly_expenses, 2)
            savings_pct = round((savings_amount / monthly_income) * 100.0, 2)

            rows.append(
                {
                    "profile_id": profile_id,
                    "monthly_income": round(monthly_income, 2),
                    "monthly_expenses": monthly_expenses,
                    "avg_transaction_amount": avg_tx,
                    "food_expenditure": food_exp,
                    "shopping_expenditure": shop_exp,
                    "entertainment_expenditure": ent_exp,
                    "savings_amount": savings_amount,
                    "savings_percentage": savings_pct,
                    "transaction_frequency": tx_freq,
                }
            )
            profile_id += 1

    df = pd.DataFrame(rows).sample(frac=1.0, random_state=seed).reset_index(drop=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    return df


if __name__ == "__main__":
    tx_df = generate_transactions_dataset()
    prof_df = generate_spending_profiles_dataset()
    print(f"Generated {len(tx_df)} transactions -> {TRANSACTIONS_CSV}")
    print(f"Generated {len(prof_df)} spending profiles -> {PROFILES_CSV}")
