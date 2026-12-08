"""Forecast backtest: compare forecast_option_demand with simple baselines.

Usage: python scripts/backtest_forecast.py
Hides the last 14 days at several cutoffs, predicts them, and reports
per-option MAE and total bias for the current model, the previous
7d65/28d35 blend, a 28-day mean, and an all-zero forecast.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from modules.analysis import forecast_option_demand  # noqa: E402
from modules.data_loader import load_data  # noqa: E402

HORIZON = 14
KEY = ["product_code", "color", "size"]


def main() -> None:
    data = load_data(Path(__file__).resolve().parents[1])
    sales, inv = data["sales"], data["inventory"]
    last = sales["sale_date"].max()
    rows = []
    for back in range(14, 63, 7):
        cutoff = last - pd.Timedelta(days=back)
        train = sales[sales["sale_date"] <= cutoff]
        test = sales[(sales["sale_date"] > cutoff) & (sales["sale_date"] <= cutoff + pd.Timedelta(days=HORIZON))]
        f = forecast_option_demand(train, inv, cutoff, 30).set_index(KEY)
        actual = test.groupby(KEY)["quantity"].sum().reindex(f.index).fillna(0)
        r7 = f["recent7_qty"] / 7
        r28 = f["recent28_qty"] / 28
        old = np.where(f["recent28_qty"] > 0, np.where(f["recent7_qty"] > 0, r7 * .65 + r28 * .35, r28), r7)
        preds = {
            "current(56d80+7d20)": f["daily_demand"].values,
            "previous(7d65+28d35)": old,
            "naive 28d mean": r28.values,
            "zero": np.zeros(len(f)),
        }
        for name, rate in preds.items():
            p = np.asarray(rate) * HORIZON
            rows.append((name, abs(p - actual.values).mean(), p.sum() - actual.sum()))
    df = pd.DataFrame(rows, columns=["method", "MAE", "bias"])
    out = df.groupby("method").agg(MAE=("MAE", "mean"), mean_bias=("bias", "mean"), abs_bias=("bias", lambda x: abs(x).mean()))
    print(out.sort_values("MAE").round(3).to_string())


if __name__ == "__main__":
    main()
