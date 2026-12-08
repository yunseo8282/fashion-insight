"""판매·재고 분석 함수와 자동 인사이트 문장 생성 (순수 pandas, Streamlit 비의존)."""
from __future__ import annotations

import numpy as np
import pandas as pd

WEEKDAYS = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]


def won(x: float) -> str:
    return f"{x:,.0f}원"


# ------------------------------------------------------------------ 판매
def compute_kpis(sales: pd.DataFrame, inv: pd.DataFrame, products: pd.DataFrame) -> dict:
    total = int(sales["sales_amount_krw"].sum())
    list_total = float((sales["list_price_krw"] * sales["quantity"]).sum())
    return {
        "total_sales": total,
        "total_qty": int(sales["quantity"].sum()),
        "n_products": int(products["product_code"].nunique()),
        "total_stock": int(inv["stock_qty"].sum()),
        "low_options": int(inv["is_low"].sum()),
        "soldout_options": int(inv["is_soldout"].sum()),
        "margin": float(sales["gross_profit_krw"].sum() / total) if total else 0.0,
        "avg_discount": float(1 - total / list_total) if list_total else 0.0,
        "orders": int(sales["transaction_id"].nunique()),
    }



def compare_sales_periods(current: pd.DataFrame, previous: pd.DataFrame) -> dict:
    """동일 길이의 두 기간 매출·수량·거래 건수를 비교한다."""
    fields = {
        "sales": "sales_amount_krw",
        "quantity": "quantity",
        "orders": "transaction_id",
    }
    result = {}
    for key, column in fields.items():
        now = float(current[column].sum()) if key != "orders" else float(current[column].nunique())
        before = float(previous[column].sum()) if key != "orders" else float(previous[column].nunique())
        change = ((now / before) - 1) * 100 if before > 0 else None
        result[key] = {"current": now, "previous": before, "change_pct": change}
    return result


def daily_sales(sales: pd.DataFrame) -> pd.DataFrame:
    """일별 매출. 판매가 없는 날도 0으로 채워 7일 이동평균을 계산한다."""
    if sales.empty:
        return pd.DataFrame(columns=["sale_date", "sales_amount_krw", "quantity", "ma7"])
    d = sales.groupby("sale_date").agg(sales_amount_krw=("sales_amount_krw", "sum"), quantity=("quantity", "sum"))
    full = pd.date_range(d.index.min(), d.index.max(), freq="D")
    d = d.reindex(full, fill_value=0).rename_axis("sale_date").reset_index()
    d["ma7"] = d["sales_amount_krw"].rolling(7, min_periods=1).mean()
    return d


def monthly_sales(sales: pd.DataFrame) -> pd.DataFrame:
    return (
        sales.groupby("month")
        .agg(sales_amount_krw=("sales_amount_krw", "sum"), quantity=("quantity", "sum"), orders=("transaction_id", "nunique"))
        .reset_index()
        .sort_values("month")
    )


def category_summary(sales: pd.DataFrame) -> pd.DataFrame:
    g = (
        sales.groupby("category")
        .agg(
            sales_amount_krw=("sales_amount_krw", "sum"),
            quantity=("quantity", "sum"),
            orders=("transaction_id", "nunique"),
            gross_profit_krw=("gross_profit_krw", "sum"),
            avg_discount=("discount_rate", "mean"),
        )
        .reset_index()
    )
    tot = g["sales_amount_krw"].sum()
    g["share"] = g["sales_amount_krw"] / tot if tot else 0.0
    g["margin"] = np.where(g["sales_amount_krw"] > 0, g["gross_profit_krw"] / g["sales_amount_krw"].where(g["sales_amount_krw"] > 0, 1), 0.0)
    return g.sort_values("sales_amount_krw", ascending=False).reset_index(drop=True)


def product_performance(sales: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    """상품별 판매 성과. 판매가 없는 상품도 0으로 포함한다."""
    g = sales.groupby("product_code").agg(
        quantity=("quantity", "sum"),
        revenue=("sales_amount_krw", "sum"),
        orders=("transaction_id", "nunique"),
        gross_profit=("gross_profit_krw", "sum"),
        avg_discount=("discount_rate", "mean"),
    )
    perf = products[["product_code", "label", "product_name", "category", "list_price_krw"]].merge(
        g, how="left", left_on="product_code", right_index=True
    )
    for c in ["quantity", "revenue", "orders", "gross_profit"]:
        perf[c] = perf[c].fillna(0).astype(int)
    perf["avg_discount"] = perf["avg_discount"].fillna(0.0)
    return perf


def discount_effect(sales: pd.DataFrame) -> pd.DataFrame:
    d = sales.assign(discount_pct=(sales["discount_rate"] * 100).round().astype(int))
    g = (
        d.groupby("discount_pct")
        .agg(orders=("transaction_id", "count"), quantity=("quantity", "sum"), revenue=("sales_amount_krw", "sum"), avg_qty=("quantity", "mean"))
        .reset_index()
    )
    g["label"] = np.where(g["discount_pct"] == 0, "정가", g["discount_pct"].astype(str) + "% 할인")
    return g



def variant_sales_summary(sales: pd.DataFrame, dimension: str) -> pd.DataFrame:
    """선택 기간의 색상·사이즈별 판매 실적과 매출 비중을 계산한다."""
    if dimension not in {"color", "size"}:
        raise ValueError("dimension은 color 또는 size만 사용할 수 있습니다.")
    if sales.empty:
        return pd.DataFrame(columns=[dimension, "quantity", "revenue", "orders", "avg_discount", "share"])
    result = (
        sales.groupby(dimension, dropna=False)
        .agg(
            quantity=("quantity", "sum"),
            revenue=("sales_amount_krw", "sum"),
            orders=("transaction_id", "nunique"),
            avg_discount=("discount_rate", "mean"),
        )
        .reset_index()
    )
    total = result["revenue"].sum()
    result["share"] = result["revenue"] / total if total else 0.0
    return result.sort_values("quantity", ascending=False).reset_index(drop=True)


def variant_stock_summary(inv: pd.DataFrame, dimension: str) -> pd.DataFrame:
    """색상·사이즈별 현재고와 재고 기준 기간 판매율을 계산한다."""
    if dimension not in {"color", "size"}:
        raise ValueError("dimension은 color 또는 size만 사용할 수 있습니다.")
    if inv.empty:
        return pd.DataFrame(columns=[dimension, "stock", "sold", "sell_through", "options", "low_options", "soldout"])
    result = (
        inv.groupby(dimension, dropna=False)
        .agg(
            stock=("stock_qty", "sum"),
            sold=("sold_qty_in_period", "sum"),
            opening=("opening_stock", "sum"),
            replenished=("replenishment_qty", "sum"),
            options=("stock_qty", "size"),
            low_options=("is_low", "sum"),
            soldout=("is_soldout", "sum"),
        )
        .reset_index()
    )
    denominator = result["opening"] + result["replenished"]
    result["sell_through"] = np.where(denominator > 0, result["sold"] / denominator, 0.0)
    return result.drop(columns=["opening", "replenished"]).sort_values("sell_through", ascending=False).reset_index(drop=True)


def slow_sellers(perf: pd.DataFrame, stock_by_product: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """판매량 하위 N개 상품(+현재고)."""
    s = perf.merge(stock_by_product[["product_code", "stock"]], on="product_code", how="left")
    s["stock"] = s["stock"].fillna(0).astype(int)
    return s.sort_values(["quantity", "revenue"]).head(n).reset_index(drop=True)


# ------------------------------------------------------------------ 재고
def stock_by_dim(inv: pd.DataFrame, dim: str) -> pd.DataFrame:
    g = (
        inv.groupby(dim)
        .agg(stock=("stock_qty", "sum"), options=("stock_qty", "size"), low_options=("is_low", "sum"), soldout=("is_soldout", "sum"), sold=("sold_qty_in_period", "sum"))
        .reset_index()
    )
    g["low_rate"] = g["low_options"] / g["options"]
    return g


def product_stock_summary(inv: pd.DataFrame, period_days: int) -> pd.DataFrame:
    """상품별 재고·회전율·재고소진일수 (inventory.csv 전체 기간 기준)."""
    g = (
        inv.groupby("product_code")
        .agg(
            label=("label", "first"),
            category=("category", "first"),
            opening=("opening_stock", "sum"),
            replenished=("replenishment_qty", "sum"),
            sold=("sold_qty_in_period", "sum"),
            stock=("stock_qty", "sum"),
            options=("stock_qty", "size"),
            low_options=("is_low", "sum"),
            soldout_options=("is_soldout", "sum"),
        )
        .reset_index()
    )
    g["avg_stock"] = (g["opening"] + g["stock"]) / 2
    g["turnover"] = np.where(g["avg_stock"] > 0, g["sold"] / g["avg_stock"].where(g["avg_stock"] > 0, 1), 0.0)
    g["daily_velocity"] = g["sold"] / max(period_days, 1)
    g["cover_days"] = np.where(g["daily_velocity"] > 0, g["stock"] / g["daily_velocity"].where(g["daily_velocity"] > 0, 1), np.nan)
    g["sell_through"] = np.where((g["opening"] + g["replenished"]) > 0, g["sold"] / (g["opening"] + g["replenished"]).where((g["opening"] + g["replenished"]) > 0, 1), 0.0)
    return g


def overstock(ps: pd.DataFrame, cover_days: int) -> pd.DataFrame:
    """재고소진일수가 기준 이상이거나 판매가 전혀 없는 상품."""
    m = ps[(ps["stock"] > 0) & (ps["cover_days"].isna() | (ps["cover_days"] >= cover_days))]
    return m.assign(_k=m["cover_days"].fillna(1e9)).sort_values("_k", ascending=False).drop(columns="_k").reset_index(drop=True)


def replenishment_plan(inv: pd.DataFrame, period_days: int, target_days: int = 30) -> pd.DataFrame:
    """재고 부족 옵션별 보충 권장 수량 = 목표일수 판매 예상량 + 안전재고(reorder_level) - 현재고."""
    d = inv[inv["is_low"]].copy()
    d["daily_velocity"] = d["sold_qty_in_period"] / max(period_days, 1)
    d["target_stock"] = np.ceil(d["daily_velocity"] * target_days).astype(int) + d["reorder_level"]
    d["recommended_qty"] = (d["target_stock"] - d["stock_qty"]).clip(lower=0).astype(int)
    d["status"] = np.where(d["is_soldout"], "품절", "부족")
    d = d.sort_values(["is_soldout", "sold_qty_in_period", "recommended_qty"], ascending=False)
    return d.reset_index(drop=True)


def product_quadrants(ps: pd.DataFrame) -> pd.DataFrame:
    """판매량(중앙값 기준) × 재고(중앙값 기준) 4분면 분류."""
    q = ps.copy()
    if q.empty:
        q["segment"] = []
        return q
    ms, mk = q["sold"].median(), q["stock"].median()
    hi_s, hi_k = q["sold"] >= ms, q["stock"] >= mk
    q["segment"] = np.select(
        [hi_s & ~hi_k, hi_s & hi_k, ~hi_s & hi_k],
        ["보충 우선 (판매↑ 재고↓)", "유지 (판매↑ 재고↑)", "할인·소진 검토 (판매↓ 재고↑)"],
        default="신중 재주문 (판매↓ 재고↓)",
    )
    q.attrs["median_sold"], q.attrs["median_stock"] = float(ms), float(mk)
    return q


# ------------------------------------------------------------------ 인사이트
def _names(series: pd.Series, k: int = 3) -> str:
    items = [f"'{x}'" for x in series.head(k)]
    return ", ".join(items)


def generate_insights(sales: pd.DataFrame, inv: pd.DataFrame, products: pd.DataFrame, period_days: int, cover_threshold: int = 250) -> list[dict]:
    """필터가 적용된 데이터를 바탕으로 매장 운영용 해석 문장을 만든다."""
    out: list[dict] = []

    def add(kind: str, title: str, text: str):
        out.append({"kind": kind, "title": title, "text": text})

    ps = product_stock_summary(inv, period_days) if not inv.empty else pd.DataFrame()

    if not sales.empty:
        perf = product_performance(sales, products)
        by_qty = perf.sort_values("quantity", ascending=False)
        by_rev = perf.sort_values("revenue", ascending=False)
        q1, r1 = by_qty.iloc[0], by_rev.iloc[0]
        total = perf["revenue"].sum()
        text = f"가장 많이 판매된 상품은 '{q1['label']}'({q1['quantity']:,}개)입니다. "
        if q1["product_code"] == r1["product_code"]:
            text += f"매출에서도 1위(전체의 {r1['revenue'] / total:.1%})로, 수요와 매출 기여가 모두 가장 큰 핵심 상품입니다."
        else:
            text += (
                f"매출 1위는 '{r1['label']}'({won(r1['revenue'])}, {r1['revenue'] / total:.1%})로, "
                "판매량은 많아도 객단가가 낮은 상품과 고단가 상품이 나뉘어 있습니다. 진열 시 두 상품을 함께 노출하는 전략이 유효합니다."
            )
        add("good", "베스트셀러", text)

        cat = category_summary(sales)
        c1 = cat.iloc[0]
        text = f"'{c1['category']}' 카테고리가 매출의 {c1['share']:.1%}({won(c1['sales_amount_krw'])})를 차지해 가장 큰 기여를 합니다."
        if len(cat) > 1:
            c2 = cat.iloc[-1]
            text += f" 반대로 매출 비중이 가장 낮은 카테고리는 '{c2['category']}'({c2['share']:.1%})로, 구색 확대나 프로모션 여부를 검토할 수 있습니다."
            best_margin = cat.sort_values("margin", ascending=False).iloc[0]
            if best_margin["category"] != c1["category"]:
                text += f" 한편 매출총이익률이 가장 높은 카테고리는 '{best_margin['category']}'({best_margin['margin']:.1%})입니다."
        add("info", "카테고리 기여도", text)

        mon = monthly_sales(sales)
        if len(mon) >= 2:
            best = mon.sort_values("sales_amount_krw", ascending=False).iloc[0]
            first, last = mon.iloc[0], mon.iloc[-1]
            chg = (last["sales_amount_krw"] / first["sales_amount_krw"] - 1) if first["sales_amount_krw"] else 0
            direction = "증가" if chg > 0 else "감소"
            add(
                "info",
                "월별 추이",
                f"월 매출은 {best['month']}이 {won(best['sales_amount_krw'])}으로 가장 높았고, "
                f"첫 달({first['month']}) 대비 마지막 달({last['month']})은 {abs(chg):.1%} {direction}했습니다. "
                + ("계절 수요가 살아나는 구간이므로 인기 상품의 재고를 앞당겨 확보해야 합니다." if chg > 0.05 else "수요가 둔화되는 구간이므로 재고 확대보다 소진 중심의 운영이 적합합니다." if chg < -0.05 else "큰 변동 없이 안정적인 흐름입니다."),
            )

        wd = sales.groupby("weekday")["sales_amount_krw"].sum()
        if len(wd) >= 3 and wd.sum() > 0:
            add(
                "info",
                "요일별 패턴",
                f"요일별로는 {WEEKDAYS[int(wd.idxmax())]} 매출이 가장 높고({wd.max() / wd.sum():.1%}), {WEEKDAYS[int(wd.idxmin())]}이 가장 낮습니다. "
                "매출이 높은 요일에 인력과 진열을 집중하고, 낮은 요일에는 이벤트로 방문을 유도해 볼 수 있습니다.",
            )

        de = discount_effect(sales)
        if len(de) >= 2:
            full = de[de["discount_pct"] == 0]
            disc = sales[sales["discount_rate"] > 0]
            if not full.empty and not disc.empty:
                fq, dq = float(full["avg_qty"].iloc[0]), float(disc["quantity"].mean())
                share = disc["sales_amount_krw"].sum() / sales["sales_amount_krw"].sum()
                dm = disc["gross_profit_krw"].sum() / disc["sales_amount_krw"].sum() if disc["sales_amount_krw"].sum() else 0
                fm_df = sales[sales["discount_rate"] == 0]
                fm = fm_df["gross_profit_krw"].sum() / fm_df["sales_amount_krw"].sum() if fm_df["sales_amount_krw"].sum() else 0
                if dq > fq * 1.05:
                    verdict = "할인 거래의 건당 판매 수량이 더 많아 할인이 수량 증대에 기여한 것으로 보입니다."
                elif dq < fq * 0.95:
                    verdict = "할인을 해도 건당 판매 수량이 늘지 않아, 할인이 수요를 만들었다고 보기 어렵습니다. 마진을 지키는 방향이 낫습니다."
                else:
                    verdict = "할인 여부에 따라 건당 판매 수량 차이가 거의 없어, 할인이 판매량을 끌어올린다는 근거는 약합니다."
                add(
                    "warn" if dq <= fq * 1.05 else "info",
                    "할인 효과",
                    f"정가 거래의 건당 평균 {fq:.2f}개, 할인 거래는 {dq:.2f}개입니다. {verdict} "
                    f"할인 거래는 매출의 {share:.1%}를 차지하며 매출총이익률은 {dm:.1%}(정가 {fm:.1%})입니다.",
                )

    if not inv.empty:
        low = inv[inv["is_low"]]
        sold_out = int(inv["is_soldout"].sum())
        plan = replenishment_plan(inv, period_days)
        if len(low):
            prod_low = (
                low.groupby("label").agg(n=("stock_qty", "size"), sold=("sold_qty_in_period", "sum")).sort_values(["n", "sold"], ascending=False)
            )
            text = (
                f"재고가 기준 이하인 옵션은 전체 {len(inv):,}개 중 {len(low):,}개({len(low) / len(inv):.1%})이며, 이 중 품절은 {sold_out:,}개입니다. "
                f"부족 옵션이 가장 많은 상품은 {_names(prod_low.index.to_series())} 순입니다."
            )
            by_size = stock_by_dim(inv, "size").sort_values("low_rate", ascending=False).iloc[0]
            by_color = stock_by_dim(inv, "color").sort_values("low_rate", ascending=False).iloc[0]
            text += f" 사이즈는 '{by_size['size']}'({by_size['low_rate']:.0%}), 색상은 '{by_color['color']}'({by_color['low_rate']:.0%})에서 부족 비율이 가장 높습니다."
            add("bad", "재고 부족", text)

            top = plan.head(3)
            if len(top):
                items = ", ".join(f"'{r['label']} {r['color']}/{r['size']}'" for _, r in top.iterrows())
                add(
                    "bad",
                    "우선 보충 대상",
                    f"판매 속도가 빠른데 재고가 바닥난 {items} 순으로 보충이 시급합니다. "
                    f"부족 옵션을 향후 30일 판매 예상량 + 안전재고 수준으로 채우려면 총 {int(plan['recommended_qty'].sum()):,}개가 필요합니다.",
                )
        else:
            add("good", "재고 부족", "현재 재고 부족 옵션이 없습니다.")

        if not ps.empty:
            over = overstock(ps, cover_threshold)
            slow_hi = product_quadrants(ps)
            slow_hi = slow_hi[slow_hi["segment"].str.startswith("할인")].sort_values("stock", ascending=False)
            if len(over):
                add(
                    "warn",
                    "과잉 재고",
                    f"현재 판매 속도 기준 재고가 {cover_threshold}일 이상 가는 상품이 {len(over)}개입니다. "
                    f"특히 {_names(over['label'])} 등은 재고 소진까지 오래 걸리므로 추가 발주를 중단하고 프로모션·셋업 묶음 판매로 소진하는 것이 좋습니다.",
                )
            elif len(slow_hi):
                add("warn", "판매 부진·재고 과다", f"판매량은 평균 이하인데 재고는 많은 상품({_names(slow_hi['label'])} 등)은 소진 전략이 필요합니다.")
            if len(ps) >= 4:
                t = ps.sort_values("turnover", ascending=False)
                add(
                    "info",
                    "재고 회전율",
                    f"재고 회전율이 가장 높은 상품은 '{t.iloc[0]['label']}'({t.iloc[0]['turnover']:.2f}회), 가장 낮은 상품은 '{t.iloc[-1]['label']}'({t.iloc[-1]['turnover']:.2f}회)입니다. "
                    "회전율이 낮은 상품은 재고가 묶여 현금 흐름을 압박하므로 다음 입고 수량을 줄이는 것이 바람직합니다.",
                )
    return out



def forecast_option_demand(
    sales: pd.DataFrame,
    inventory: pd.DataFrame,
    as_of_date=None,
    target_days: int = 30,
) -> pd.DataFrame:
    """최근 56일 판매 속도에 최근 7일 속도를 일부 반영해 옵션별 수요와 재고 위험을 추정한다.

    통계적 기준선(최근 56일 80%, 최근 7일 20%)이며 머신러닝·계절성 예측은 아니다.
    가중치는 scripts/backtest_forecast.py로 최근 14일 예측 오차를 비교해 정했다.
    """
    columns = [
        "product_code", "label", "category", "color", "size", "stock_qty",
        "reorder_level", "recent7_qty", "recent28_qty", "recent56_qty", "daily_demand",
        "forecast_7d", "forecast_30d", "cover_days", "recommended_qty",
        "risk", "confidence",
    ]
    if inventory.empty:
        return pd.DataFrame(columns=columns)

    inv = inventory.copy()
    if sales.empty:
        as_of = pd.Timestamp(as_of_date) if as_of_date is not None else pd.Timestamp.today().normalize()
        recent = pd.DataFrame(columns=["product_code", "color", "size", "recent7_qty", "recent28_qty", "recent56_qty"])
        window56 = 56
    else:
        s = sales.copy()
        s["sale_date"] = pd.to_datetime(s["sale_date"])
        as_of = pd.Timestamp(as_of_date) if as_of_date is not None else s["sale_date"].max().normalize()
        s = s[s["sale_date"] <= as_of]
        recent7 = s[s["sale_date"] >= as_of - pd.Timedelta(days=6)]
        recent28 = s[s["sale_date"] >= as_of - pd.Timedelta(days=27)]
        recent56 = s[s["sale_date"] >= as_of - pd.Timedelta(days=55)]
        # 데이터 시작일이 56일보다 가까우면 실제 관측 일수로 나눠 과소추정을 막는다.
        window56 = int(max(1, min(56, (as_of - s["sale_date"].min()).days + 1))) if not s.empty else 56
        keys = ["product_code", "color", "size"]
        q7 = recent7.groupby(keys)["quantity"].sum().rename("recent7_qty")
        q28 = recent28.groupby(keys)["quantity"].sum().rename("recent28_qty")
        q56 = recent56.groupby(keys)["quantity"].sum().rename("recent56_qty")
        recent = pd.concat([q7, q28, q56], axis=1).fillna(0).reset_index()

    out = inv.merge(recent, on=["product_code", "color", "size"], how="left")
    out[["recent7_qty", "recent28_qty", "recent56_qty"]] = out[["recent7_qty", "recent28_qty", "recent56_qty"]].fillna(0)
    out["rate7"] = out["recent7_qty"] / 7
    out["rate56"] = out["recent56_qty"] / window56
    out["daily_demand"] = np.where(
        out["recent56_qty"] > 0,
        np.where(out["recent7_qty"] > 0, out["rate7"] * 0.2 + out["rate56"] * 0.8, out["rate56"]),
        0.0,
    )
    out["forecast_7d"] = np.ceil(out["daily_demand"] * 7).astype(int)
    out["forecast_30d"] = np.ceil(out["daily_demand"] * 30).astype(int)
    out["cover_days"] = np.where(
        out["daily_demand"] > 0,
        out["stock_qty"] / out["daily_demand"].where(out["daily_demand"] > 0, 1),
        np.nan,
    )
    target_stock = np.ceil(out["daily_demand"] * max(int(target_days), 1)) + out["reorder_level"]
    out["recommended_qty"] = (target_stock - out["stock_qty"]).clip(lower=0).astype(int)
    out["risk"] = np.select(
        [
            (out["daily_demand"] > 0) & (out["stock_qty"] <= 0),
            (out["daily_demand"] > 0) & (out["cover_days"] <= 7),
            (out["daily_demand"] > 0) & (out["cover_days"] <= 14),
            out["recent56_qty"] <= 0,
            out["recommended_qty"] > 0,
        ],
        ["품절", "7일 내 소진 위험", "14일 내 소진 위험", "판매 신호 없음", "보충 검토"],
        default="안정",
    )
    out["confidence"] = np.select(
        [out["recent28_qty"] >= 15, out["recent28_qty"] >= 5, out["recent28_qty"] > 0],
        ["보통", "낮음", "매우 낮음"],
        default="데이터 없음",
    )
    return out[columns].sort_values(
        ["risk", "recommended_qty", "forecast_30d"],
        ascending=[True, False, False],
    ).reset_index(drop=True)



def setup_pair_summary(sales: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    """셋업 매칭 상품의 판매 균형과 동일 날짜·색상 동반 판매 흐름을 요약한다.

    주의: transaction_id가 상품 행마다 고유한 데이터에서는 실제 한 거래 내 세트 구매 여부를
    확인할 수 없다. 동반 판매는 같은 날짜·색상에 양쪽 상품 판매가 모두 관측된 경우의 대리지표다.
    """
    cols = [
        "pair_id", "upper_code", "upper_name", "lower_code", "lower_name",
        "upper_qty", "lower_qty", "upper_revenue", "lower_revenue",
        "upper_active_days", "lower_active_days", "shared_color_days",
        "shared_day_qty", "qty_gap", "stronger_side", "recommendation",
    ]
    if products.empty or sales.empty or "setup_pair" not in products.columns:
        return pd.DataFrame(columns=cols)

    p = products.copy()
    p["product_code"] = p["product_code"].astype(str)
    p["category"] = p["category"].fillna("").astype(str)
    pairs = []
    for _, row in p.iterrows():
        links = [x.strip() for x in str(row.get("setup_pair", "") or "").split("/") if x.strip()]
        for linked_code in links:
            linked = p[p["product_code"] == linked_code]
            if linked.empty:
                continue
            other = linked.iloc[0]
            if row["category"] == "팬츠" and other["category"] != "팬츠":
                upper, lower = other, row
            elif other["category"] == "팬츠" and row["category"] != "팬츠":
                upper, lower = row, other
            else:
                continue
            pair_id = f"{upper['product_code']}+{lower['product_code']}"
            if pair_id not in [x["pair_id"] for x in pairs]:
                pairs.append({
                    "pair_id": pair_id,
                    "upper_code": upper["product_code"], "upper_name": upper["product_name"],
                    "lower_code": lower["product_code"], "lower_name": lower["product_name"],
                })
    if not pairs:
        return pd.DataFrame(columns=cols)

    s = sales.copy()
    s["sale_date"] = pd.to_datetime(s["sale_date"]).dt.date
    rows = []
    for pair in pairs:
        pair_sales = s[s["product_code"].isin([pair["upper_code"], pair["lower_code"]])]
        up = pair_sales[pair_sales["product_code"] == pair["upper_code"]]
        low = pair_sales[pair_sales["product_code"] == pair["lower_code"]]
        up_keys = set(zip(up["sale_date"], up["color"].astype(str)))
        low_keys = set(zip(low["sale_date"], low["color"].astype(str)))
        shared = up_keys & low_keys
        shared_qty = 0
        for day, color in shared:
            uq = up[(up["sale_date"] == day) & (up["color"].astype(str) == color)]["quantity"].sum()
            lq = low[(low["sale_date"] == day) & (low["color"].astype(str) == color)]["quantity"].sum()
            shared_qty += int(min(uq, lq))
        uq, lq = int(up["quantity"].sum()), int(low["quantity"].sum())
        if uq > lq:
            side = "상의 판매 우세"
            recommendation = "하의 연계 제안 강화"
        elif lq > uq:
            side = "하의 판매 우세"
            recommendation = "상의 연계 제안 강화"
        else:
            side = "판매 균형"
            recommendation = "셋업 동시 진열 유지"
        rows.append({
            **pair,
            "upper_qty": uq, "lower_qty": lq,
            "upper_revenue": int(up["sales_amount_krw"].sum()),
            "lower_revenue": int(low["sales_amount_krw"].sum()),
            "upper_active_days": int(up["sale_date"].nunique()),
            "lower_active_days": int(low["sale_date"].nunique()),
            "shared_color_days": len(shared), "shared_day_qty": shared_qty,
            "qty_gap": abs(uq - lq), "stronger_side": side,
            "recommendation": recommendation,
        })
    return pd.DataFrame(rows, columns=cols).sort_values(
        ["upper_qty", "lower_qty"], ascending=False
    ).reset_index(drop=True)



def daily_operations_report(
    sales: pd.DataFrame,
    inventory: pd.DataFrame,
    products: pd.DataFrame,
    forecast: pd.DataFrame | None = None,
) -> dict:
    """선택 기간 판매와 현재 재고를 바탕으로 매장 운영 요약 및 우선 실행 항목을 만든다."""
    revenue = int(sales["sales_amount_krw"].sum()) if not sales.empty else 0
    quantity = int(sales["quantity"].sum()) if not sales.empty else 0
    orders = int(sales["transaction_id"].nunique()) if not sales.empty else 0
    best = None
    if not sales.empty:
        perf = product_performance(sales, products)
        sold = perf[perf["quantity"] > 0].sort_values(
            ["quantity", "revenue"], ascending=False
        )
        if not sold.empty:
            best = sold.iloc[0].to_dict()

    low = inventory[inventory["is_low"]] if not inventory.empty and "is_low" in inventory else inventory.iloc[0:0]
    soldout = inventory[inventory["is_soldout"]] if not inventory.empty and "is_soldout" in inventory else inventory.iloc[0:0]
    slow = pd.DataFrame()
    if not inventory.empty:
        stock_by_product = inventory.groupby(["product_code", "label"], as_index=False).agg(
            stock=("stock_qty", "sum"),
            sold=("sold_qty_in_period", "sum"),
        )
        slow = stock_by_product[(stock_by_product["stock"] > 0) & (stock_by_product["sold"] == 0)]
        slow = slow.sort_values("stock", ascending=False).head(10)

    urgent = pd.DataFrame()
    replenish_qty = 0
    if forecast is not None and not forecast.empty:
        urgent = forecast[forecast["risk"].isin(["품절", "7일 내 소진 위험", "14일 내 소진 위험"])]
        replenish_qty = int(forecast["recommended_qty"].sum())

    actions = []
    if len(soldout):
        actions.append({
            "priority": "긴급", "task": "품절 옵션 확인",
            "reason": f"현재 품절 옵션 {len(soldout):,}개",
            "action": "실재고와 전산 수량을 대조하고 입고 가능 여부를 확인합니다.",
        })
    if len(urgent):
        actions.append({
            "priority": "긴급", "task": "단기 소진 위험 상품 점검",
            "reason": f"7일·14일 내 소진 위험 옵션 {len(urgent):,}개",
            "action": "판매 속도와 입고 리드타임을 확인해 보충 우선순위를 정합니다.",
        })
    if len(low):
        actions.append({
            "priority": "높음", "task": "부족 옵션 보충 검토",
            "reason": f"재주문 기준 이하 옵션 {len(low):,}개 · 예측 기준 권장 보충 {replenish_qty:,}개",
            "action": "창고·타 매장 재고를 확인한 뒤 이동 또는 발주를 검토합니다.",
        })
    if best:
        actions.append({
            "priority": "높음", "task": "베스트셀러 진열·사이즈 점검",
            "reason": f"{best['label']} 판매 {int(best['quantity']):,}개로 조회 기간 판매 1위",
            "action": "주력 사이즈 재고를 확인하고 관련 코디 상품을 함께 노출합니다.",
        })
    if not slow.empty:
        names = ", ".join(slow["label"].head(3).astype(str))
        actions.append({
            "priority": "보통", "task": "장기 미판매 재고 확인",
            "reason": f"재고는 있으나 기간 판매가 없는 상품 {len(slow):,}개 (예: {names})",
            "action": "상품 노출·사이즈 구성·가격 정책을 확인하고 소진 전략을 검토합니다.",
        })
    if not actions:
        actions.append({
            "priority": "보통", "task": "일반 운영 점검",
            "reason": "현재 데이터에서 긴급 조치 항목이 확인되지 않았습니다.",
            "action": "인기 옵션 재고와 매장 진열 상태를 정기적으로 확인합니다.",
        })

    return {
        "sales": revenue, "quantity": quantity, "orders": orders,
        "average_order": int(round(revenue / orders)) if orders else 0,
        "best_product": best,
        "low_options": int(len(low)), "soldout_options": int(len(soldout)),
        "urgent_options": int(len(urgent)), "recommended_qty": replenish_qty,
        "slow_products": slow.reset_index(drop=True),
        "actions": pd.DataFrame(actions),
    }
