"""Forecast backtest: compare forecast_option_demand with simple baselines.

Usage: python scripts/backtest_forecast.py
Hides the last 14 days, predicts them, and reports per-option MAE for
the current model, a 28-day mean baseline, and an all-zero forecast.
"""
import sys
from pathlib import Path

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
    for back in (14, 21, 28):
        cutoff = last - pd.Timedelta(days=back)
        train = sales[sales["sale_date"] <= cutoff]
        test = sales[(sales["sale_date"] > cutoff) & (sales["sale_date"] <= cutoff + pd.Timedelta(days=HORIZON))]
        f = forecast_option_demand(train, inv, cutoff, 30)
        actual = test.groupby(KEY)["quantity"].sum().rename("actual")
        m = f.set_index(KEY).join(actual).fillna({"actual": 0})
        m["pred"] = m["daily_demand"] * HORIZON
        tr = train[train["sale_date"] > cutoff - pd.Timedelta(days=28)]
        base = tr.groupby(KEY)["quantity"].sum() / 28 * HORIZON
        m["naive28"] = base.reindex(m.index).fillna(0)
        print(f"cutoff {cutoff.date()}: MAE model={abs(m.pred-m.actual).mean():.3f} "
              f"naive28={abs(m.naive28-m.actual).mean():.3f} zero={m.actual.abs().mean():.3f} "
              f"| total pred={m.pred.sum():.0f} actual={m.actual.sum():.0f}")


if __name__ == "__main__":
    main()
