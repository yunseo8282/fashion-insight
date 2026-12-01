"""CSV 로딩 · 검증 · 정제 · 테이블 결합.

- 원본 CSV 컬럼명은 절대 변경하지 않는다.
- Streamlit에 의존하지 않으므로 단독 테스트가 가능하다.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

FILES = {
    "products": "products.csv",
    "sales": "sales.csv",
    "inventory": "inventory.csv",
}

# 앱이 반드시 필요로 하는 컬럼 (그 외 컬럼은 있으면 유지, 없어도 동작)
REQUIRED_COLUMNS = {
    "products": ["product_code", "product_name", "category", "list_price_krw", "unit_cost_krw"],
    "sales": [
        "transaction_id", "sale_date", "product_code", "color", "size",
        "quantity", "list_price_krw", "discount_rate", "unit_price_krw", "sales_amount_krw",
    ],
    "inventory": [
        "product_code", "color", "size", "opening_stock", "replenishment_qty",
        "sold_qty_in_period", "stock_qty", "reorder_level",
    ],
}


class DataLoadError(Exception):
    """CSV 누락·컬럼 오류 등 앱을 계속 진행할 수 없는 문제."""


def _find_data_dir(base_dir: Path) -> Path:
    """app.py 폴더 또는 그 아래 data/ 폴더에서 CSV 3개가 모두 있는 위치를 찾는다."""
    candidates = [base_dir, base_dir / "data"]
    for d in candidates:
        if all((d / f).exists() for f in FILES.values()):
            return d
    missing = [f for f in FILES.values() if not (base_dir / f).exists() and not (base_dir / "data" / f).exists()]
    raise DataLoadError(
        "CSV 파일을 찾을 수 없습니다: " + ", ".join(missing)
        + f"\n확인한 위치: {base_dir} , {base_dir / 'data'}"
    )


def _read_csv(path: Path) -> pd.DataFrame:
    # UTF-8-SIG(BOM)로 저장된 파일도 첫 컬럼명이 깨지지 않도록 처리
    try:
        df = pd.read_csv(path, encoding="utf-8-sig", dtype=str)
    except UnicodeDecodeError:
        df = pd.read_csv(path, encoding="cp949", dtype=str)
    except Exception as e:  # 빈 파일, 파싱 오류 등
        raise DataLoadError(f"{path.name} 파일을 읽을 수 없습니다: {e}") from e
    df.columns = [c.strip().lstrip("﻿") for c in df.columns]
    for c in df.columns:
        df[c] = df[c].str.strip()
    return df


def _check_columns(name: str, df: pd.DataFrame) -> None:
    missing = [c for c in REQUIRED_COLUMNS[name] if c not in df.columns]
    if missing:
        raise DataLoadError(f"{FILES[name]}에 필요한 컬럼이 없습니다: {', '.join(missing)}")


def _num(df: pd.DataFrame, cols: list[str]) -> None:
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")


def size_sort_key(size: str):
    """숫자 사이즈(30, 95 ...)는 숫자순, 그 외는 문자순으로 정렬."""
    try:
        return (0, int(size))
    except (TypeError, ValueError):
        return (1, str(size))


def load_data(base_dir: str | Path) -> dict:
    """CSV를 읽어 정제하고 product_code 기준으로 연결한 결과를 반환한다."""
    base_dir = Path(base_dir)
    data_dir = _find_data_dir(base_dir)
    report: list[str] = []

    products = _read_csv(data_dir / FILES["products"])
    sales = _read_csv(data_dir / FILES["sales"])
    inventory = _read_csv(data_dir / FILES["inventory"])
    for name, df in (("products", products), ("sales", sales), ("inventory", inventory)):
        _check_columns(name, df)

    # ---------- products ----------
    _num(products, ["list_price_krw", "unit_cost_krw"])
    n = len(products)
    products = products.dropna(subset=["product_code", "product_name"]).drop_duplicates("product_code", keep="first")
    if len(products) != n:
        report.append(f"상품: 중복/필수값 누락 {n - len(products)}행 제거")
    products[["list_price_krw", "unit_cost_krw"]] = products[["list_price_krw", "unit_cost_krw"]].fillna(0)
    if "setup_pair" in products.columns:
        blank = int(products["setup_pair"].isna().sum())
        products["setup_pair"] = products["setup_pair"].fillna("-")
        if blank:
            report.append(f"상품: 셋업 짝 정보가 없는 {blank}개 상품은 '-'로 표시 (단품)")
    dup_name = products["product_name"].duplicated(keep=False)
    products["label"] = np.where(dup_name, products["product_name"] + " (" + products["product_code"] + ")", products["product_name"])
    valid_codes = set(products["product_code"])

    # ---------- sales ----------
    _num(sales, ["quantity", "list_price_krw", "discount_rate", "unit_price_krw", "sales_amount_krw"])
    sales["sale_date"] = pd.to_datetime(sales["sale_date"], errors="coerce")
    n = len(sales)
    sales = sales.drop_duplicates()
    sales = sales.drop_duplicates("transaction_id", keep="first")
    if len(sales) != n:
        report.append(f"판매: 중복 거래 {n - len(sales)}건 제거")
    n = len(sales)
    sales = sales.dropna(subset=["sale_date", "product_code", "quantity", "sales_amount_krw"])
    if len(sales) != n:
        report.append(f"판매: 날짜·수량·금액 결측 {n - len(sales)}건 제거")
    n = len(sales)
    sales = sales[(sales["quantity"] > 0) & (sales["sales_amount_krw"] >= 0)]
    if len(sales) != n:
        report.append(f"판매: 수량 0 이하 또는 음수 금액 {n - len(sales)}건 제거")
    n = len(sales)
    sales = sales[sales["product_code"].isin(valid_codes)]
    if len(sales) != n:
        report.append(f"판매: products.csv에 없는 상품코드 {n - len(sales)}건 제거")
    sales["discount_rate"] = sales["discount_rate"].fillna(0).clip(0, 1)
    sales["quantity"] = sales["quantity"].astype(int)
    sales["sales_amount_krw"] = sales["sales_amount_krw"].astype(int)

    # ---------- inventory ----------
    qty_cols = ["opening_stock", "replenishment_qty", "sold_qty_in_period", "stock_qty", "reorder_level"]
    _num(inventory, qty_cols)
    n = len(inventory)
    inventory = inventory.dropna(subset=["product_code", "color", "size", "stock_qty"])
    inventory = inventory.drop_duplicates(["product_code", "color", "size"], keep="first")
    if len(inventory) != n:
        report.append(f"재고: 중복/필수값 누락 {n - len(inventory)}행 제거")
    n = len(inventory)
    inventory = inventory[inventory["product_code"].isin(valid_codes)]
    if len(inventory) != n:
        report.append(f"재고: products.csv에 없는 상품코드 {n - len(inventory)}행 제거")
    inventory[qty_cols] = inventory[qty_cols].fillna(0)
    neg = int((inventory[["stock_qty", "sold_qty_in_period"]] < 0).any(axis=1).sum())
    if neg:
        report.append(f"재고: 음수 재고·판매 수량 {neg}행을 0으로 보정")
    inventory[qty_cols] = inventory[qty_cols].clip(lower=0).astype(int)

    # 참고용 점검: 기초 + 입고 - 판매 != 현재고 (현재고는 stock_qty를 그대로 사용)
    calc = inventory["opening_stock"] + inventory["replenishment_qty"] - inventory["sold_qty_in_period"]
    mismatch = int((calc != inventory["stock_qty"]).sum())
    if mismatch:
        report.append(
            f"참고: {mismatch}개 옵션은 '기초+입고-판매'가 현재고와 다릅니다 "
            "(판매량이 가용 재고를 초과한 옵션). 분석에는 stock_qty를 그대로 사용합니다."
        )

    # ---------- 연결 (product_code 기준) ----------
    pinfo = products[["product_code", "product_name", "label", "category", "unit_cost_krw"]]
    sales = sales.merge(pinfo, on="product_code", how="left", validate="m:1")
    sales["cost_krw"] = sales["unit_cost_krw"] * sales["quantity"]
    sales["gross_profit_krw"] = sales["sales_amount_krw"] - sales["cost_krw"]
    sales["month"] = sales["sale_date"].dt.to_period("M").astype(str)
    sales["weekday"] = sales["sale_date"].dt.dayofweek
    sales = sales.sort_values(["sale_date", "transaction_id"]).reset_index(drop=True)

    inventory = inventory.merge(
        products[["product_code", "product_name", "label", "category", "list_price_krw", "unit_cost_krw"]],
        on="product_code", how="left", validate="m:1",
    )
    inventory["is_low"] = inventory["stock_qty"] <= inventory["reorder_level"]
    inventory["is_soldout"] = inventory["stock_qty"] == 0
    inventory = inventory.reset_index(drop=True)

    sold_codes = set(sales["product_code"])
    no_sales = len(valid_codes - sold_codes)
    if no_sales:
        report.append(f"참고: 판매 내역이 한 건도 없는 상품 {no_sales}개")
    if not report:
        report.append("모든 검증 통과: 중복·결측·음수·조인 누락 없음")

    period_days = int((sales["sale_date"].max() - sales["sale_date"].min()).days + 1) if len(sales) else 1
    return {
        "products": products.reset_index(drop=True),
        "sales": sales,
        "inventory": inventory,
        "report": report,
        "period_days": max(period_days, 1),
        "data_dir": str(data_dir),
    }
