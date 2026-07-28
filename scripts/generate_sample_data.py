"""One-off script that generated data/sample_sales.csv (synthetic data,
not real sales figures) so the project has something to run against
out of the box."""
from __future__ import annotations

import numpy as np
import pandas as pd

rng = np.random.default_rng(42)

N_ROWS = 240
REGIONS = ["Cairo", "Alexandria", "Giza", "Mansoura"]
CATEGORIES = ["Electronics", "Home Goods", "Apparel", "Beauty"]
CHANNELS = ["Online", "Retail Store"]
CUSTOMER_TYPES = ["New", "Returning"]
BASE_PRICE = {"Electronics": 120, "Home Goods": 45, "Apparel": 35, "Beauty": 20}

dates = pd.date_range("2025-01-01", periods=52, freq="W")

rows = []
for _ in range(N_ROWS):
    date = rng.choice(dates)
    category = rng.choice(CATEGORIES, p=[0.35, 0.25, 0.25, 0.15])
    unit_price = round(BASE_PRICE[category] * rng.uniform(0.85, 1.25), 2)
    unit_cost = round(unit_price * rng.uniform(0.45, 0.75), 2)
    units_sold = int(rng.integers(1, 40))
    channel = rng.choice(CHANNELS, p=[0.6, 0.4])
    marketing_spend = round(rng.uniform(0, 300) * (1.4 if channel == "Online" else 0.6), 2)
    rows.append(
        {
            "order_date": pd.Timestamp(date).date().isoformat(),
            "region": rng.choice(REGIONS),
            "product_category": category,
            "channel": channel,
            "customer_type": rng.choice(CUSTOMER_TYPES, p=[0.4, 0.6]),
            "units_sold": units_sold,
            "unit_price": unit_price,
            "unit_cost": unit_cost,
            "marketing_spend": marketing_spend,
        }
    )

df = pd.DataFrame(rows).sort_values("order_date").reset_index(drop=True)
df.to_csv("data/sample_sales.csv", index=False)
print(f"Wrote {len(df)} rows to data/sample_sales.csv")
