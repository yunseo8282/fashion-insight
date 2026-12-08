"""FASHION INSIGHT - 의류 판매·재고 분석 대시보드 (Streamlit)

실행: streamlit run app.py
"""
from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import streamlit as st

from modules import analysis as an
from modules import charts as ch
from modules import ui
from modules.data_loader import DataLoadError, load_data, size_sort_key

st.set_page_config(page_title="FASHION INSIGHT", page_icon="👔", layout="wide")
ui.inject_css()
ui.header()

BASE_DIR = Path(__file__).resolve().parent


@st.cache_data(show_spinner="데이터를 불러오는 중입니다...")
def get_data(base_dir: str) -> dict:
    return load_data(base_dir)


try:
    DATA = get_data(str(BASE_DIR))
except DataLoadError as e:
    st.error(f"데이터를 불러올 수 없습니다.\n\n{e}")
    st.info("products.csv, sales.csv, inventory.csv 3개 파일이 app.py와 같은 폴더(또는 data/ 폴더)에 있는지 확인하세요.")
    st.stop()
except Exception as e:  # 예상하지 못한 오류도 화면에 안내
    st.error(f"데이터 처리 중 예기치 않은 오류가 발생했습니다: {e}")
    st.stop()

PRODUCTS, SALES, INV, PERIOD_DAYS = DATA["products"], DATA["sales"], DATA["inventory"], DATA["period_days"]
DMIN, DMAX = SALES["sale_date"].min().date(), SALES["sale_date"].max().date()

# 화면 표시용 한글 컬럼명 (CSV 원본 컬럼명은 그대로 두고 표시할 때만 바꾼다)
KO = {
    "product_code": "상품코드", "label": "상품명", "product_name": "상품명", "category": "카테고리", "color": "색상", "size": "사이즈",
    "list_price_krw": "정가(원)", "quantity": "판매수량", "revenue": "매출액(원)", "orders": "거래건수", "avg_discount": "평균할인율",
    "stock": "현재재고", "opening": "기초재고", "replenished": "입고", "sold": "판매량", "options": "옵션수", "low_options": "부족옵션",
    "soldout_options": "품절옵션", "turnover": "재고회전율", "cover_days": "재고소진일수", "sell_through": "판매율",
    "stock_qty": "현재고", "reorder_level": "재주문기준", "sold_qty_in_period": "기간판매량", "recommended_qty": "권장보충수량", "recent7_qty": "최근 7일 판매", "recent28_qty": "최근 28일 판매", "recent56_qty": "최근 56일 판매", "daily_demand": "일평균 예상수요", "forecast_7d": "7일 예상수요", "forecast_30d": "30일 예상수요", "cover_days": "예상 재고소진일", "risk": "재고 위험", "confidence": "예측 신뢰 참고", "upper_code": "상의 코드", "upper_name": "상의 상품", "lower_code": "하의 코드", "lower_name": "하의 상품", "upper_qty": "상의 판매량", "lower_qty": "하의 판매량", "upper_revenue": "상의 매출(원)", "lower_revenue": "하의 매출(원)", "upper_active_days": "상의 판매일수", "lower_active_days": "하의 판매일수", "shared_color_days": "동일 날짜·색상 동반 판매일", "shared_day_qty": "동반 판매일 기준 참고 수량", "qty_gap": "판매량 차이", "stronger_side": "판매 우세", "recommendation": "운영 제안",
    "status": "상태", "sale_date": "판매일", "transaction_id": "거래번호", "sales_amount_krw": "매출액(원)", "discount_rate": "할인율",
    "unit_price_krw": "판매단가(원)", "segment": "분류", "target_stock": "목표재고", "gross_profit": "매출총이익(원)",
}


def ko(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    return df[cols].rename(columns=KO)


# ------------------------------------------------------------------ 사이드바
# 카테고리가 바뀌면 이전 카테고리에서 선택한 색상·사이즈를 초기화한다.
def reset_variant_filters() -> None:
    st.session_state["filter_color"] = []
    st.session_state["filter_size"] = []


with st.sidebar:
    st.markdown("### 검색 · 필터")
    date_sel = st.date_input("판매 기간", value=(DMIN, DMAX), min_value=DMIN, max_value=DMAX)
    if isinstance(date_sel, (tuple, list)):
        d0 = date_sel[0]
        d1 = date_sel[1] if len(date_sel) > 1 else date_sel[0]
    else:
        d0 = d1 = date_sel

    # 1) 카테고리를 먼저 선택
    sel_cat = st.multiselect(
        "카테고리",
        sorted(PRODUCTS["category"].dropna().unique()),
        placeholder="전체",
        key="filter_category",
        on_change=reset_variant_filters,
    )

    # 2) 선택한 카테고리에 속한 상품의 재고 옵션만 추출
    if sel_cat:
        category_codes = PRODUCTS.loc[PRODUCTS["category"].isin(sel_cat), "product_code"]
        category_inv = INV[INV["product_code"].isin(category_codes)]
    else:
        category_inv = INV

    available_colors = sorted(category_inv["color"].dropna().unique())
    available_sizes = sorted(category_inv["size"].dropna().unique(), key=size_sort_key)

    # 3) 색상·사이즈는 해당 카테고리에 실제 존재하는 옵션만 표시
    sel_color = st.multiselect(
        "색상", available_colors, placeholder="전체", key="filter_color"
    )
    sel_size = st.multiselect(
        "사이즈", available_sizes, placeholder="전체", key="filter_size"
    )
    name_q = st.text_input("상품명 검색", placeholder="예: 코듀로이")
    code_q = st.text_input("상품 코드 검색", placeholder="예: JP11 또는 S263JP11")

    with st.expander("분석 기준 설정"):
        TARGET_DAYS = st.slider("보충 목표 일수", 7, 90, 30, help="부족 옵션을 '이 기간 동안 팔릴 양 + 안전재고'까지 채우도록 권장 수량을 계산합니다.")
        COVER_DAYS = st.slider("과잉재고 기준(재고소진일수)", 60, 720, 250, step=10, help="현재 판매 속도로 재고를 모두 파는 데 걸리는 일수가 이 값 이상이면 과잉 재고로 봅니다.")
        SLOW_N = st.slider("판매 부진 상품 수", 5, 30, 10)

# ------------------------------------------------------------------ 필터 적용
inv_f = INV
if sel_color:
    inv_f = inv_f[inv_f["color"].isin(sel_color)]
if sel_size:
    inv_f = inv_f[inv_f["size"].isin(sel_size)]

pf = PRODUCTS
if sel_cat:
    pf = pf[pf["category"].isin(sel_cat)]
if name_q.strip():
    pf = pf[pf["product_name"].str.contains(name_q.strip(), case=False, na=False, regex=False)]
if code_q.strip():
    q = code_q.strip()
    mask = pf["product_code"].str.contains(q, case=False, na=False, regex=False)
    if "style_code" in pf.columns:
        mask |= pf["style_code"].fillna("").str.contains(q, case=False, regex=False)
    pf = pf[mask]
if sel_color or sel_size:
    pf = pf[pf["product_code"].isin(inv_f["product_code"])]

codes = set(pf["product_code"])
inv_f = inv_f[inv_f["product_code"].isin(codes)]
sales_nd = SALES[SALES["product_code"].isin(codes)]  # 기간 필터 제외
if sel_color:
    sales_nd = sales_nd[sales_nd["color"].isin(sel_color)]
if sel_size:
    sales_nd = sales_nd[sales_nd["size"].isin(sel_size)]
sales_f = sales_nd[(sales_nd["sale_date"] >= pd.Timestamp(d0)) & (sales_nd["sale_date"] < pd.Timestamp(d1) + pd.Timedelta(days=1))]

# 선택 기간과 동일한 길이의 직전 기간을 비교 기준으로 계산
SELECTED_DAYS = (pd.Timestamp(d1) - pd.Timestamp(d0)).days + 1
PREVIOUS_END = pd.Timestamp(d0)
PREVIOUS_START = PREVIOUS_END - pd.Timedelta(days=SELECTED_DAYS)
sales_prev = sales_nd[
    (sales_nd["sale_date"] >= PREVIOUS_START)
    & (sales_nd["sale_date"] < PREVIOUS_END)
]

with st.sidebar:
    st.caption(f"조회 중: 상품 {len(pf)}개 · 판매 {len(sales_f):,}건 · 재고 옵션 {len(inv_f):,}개")
    with st.expander("데이터 검증 결과"):
        for line in DATA["report"]:
            st.write("• " + line)
        st.caption(f"기간: {DMIN} ~ {DMAX} ({PERIOD_DAYS}일) · 판매금액=sales_amount_krw, 현재 재고=stock_qty")

if pf.empty:
    st.warning("조건에 맞는 상품이 없습니다. 사이드바의 검색어·필터를 조정해 주세요.")
    st.stop()

# ------------------------------------------------------------------ 공통 계산
KPI = an.compute_kpis(sales_f, inv_f, pf)
PS = an.product_stock_summary(inv_f, PERIOD_DAYS)
PERF = an.product_performance(sales_f, pf)
PERIOD_TXT = f"{d0:%Y-%m-%d} ~ {d1:%Y-%m-%d}"
NO_SALES = "선택한 조건에 해당하는 판매 내역이 없습니다."
NO_INV = "선택한 조건에 해당하는 재고 옵션이 없습니다."
INSIGHTS = an.generate_insights(sales_f, inv_f, pf, PERIOD_DAYS, COVER_DAYS)
FORECAST_AS_OF = sales_nd["sale_date"].max() if not sales_nd.empty else DMAX
FORECAST = an.forecast_option_demand(sales_nd, inv_f, FORECAST_AS_OF, TARGET_DAYS)


# ------------------------------------------------------------------ 탭 렌더링
def render_dashboard() -> None:
    r1 = st.columns(4)
    with r1[0]:
        ui.kpi_card("총 매출액", an.won(KPI["total_sales"]), PERIOD_TXT)
    with r1[1]:
        ui.kpi_card("총 판매 수량", f"{KPI['total_qty']:,}개", f"거래 {KPI['orders']:,}건")
    with r1[2]:
        ui.kpi_card("상품 종류 수", f"{KPI['n_products']:,}개", "조회 조건 기준")
    with r1[3]:
        ui.kpi_card("전체 재고 수량", f"{KPI['total_stock']:,}개", f"옵션 {len(inv_f):,}개")
    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
    r2 = st.columns(4)
    with r2[0]:
        ui.kpi_card("매출총이익률", f"{KPI['margin']:.1%}", "(매출-원가)/매출 · 원가는 가상")
    with r2[1]:
        ui.kpi_card("평균 할인율", f"{KPI['avg_discount']:.1%}", "정가 대비 실판매가")
    with r2[2]:
        ui.kpi_card("재고 부족 옵션", f"{KPI['low_options']:,}개", "현재고 ≤ 재주문 기준", alert=KPI["low_options"] > 0)
    with r2[3]:
        ui.kpi_card("품절 옵션", f"{KPI['soldout_options']:,}개", "현재고 0", alert=KPI["soldout_options"] > 0)

    if not sales_f.empty:
        ui.section("선택 기간 vs 직전 동일 기간", f"비교 기준: {PREVIOUS_START:%Y-%m-%d} ~ {(PREVIOUS_END - pd.Timedelta(days=1)):%Y-%m-%d}")
        comparison = an.compare_sales_periods(sales_f, sales_prev)
        compare_cols = st.columns(3)
        compare_labels = [("sales", "매출액", an.won), ("quantity", "판매 수량", lambda v: f"{v:,.0f}개"), ("orders", "거래 건수", lambda v: f"{v:,.0f}건")]
        for col, (key, label, formatter) in zip(compare_cols, compare_labels):
            item = comparison[key]
            delta = f"{item['change_pct']:+.1f}%" if item["change_pct"] is not None else "비교 데이터 없음"
            col.metric(label, formatter(item["current"]), delta=delta, help=f"직전 동일 기간: {formatter(item['previous'])}")

    if sales_f.empty:
        st.info(NO_SALES)
    else:
        ui.section("매출 추이")
        a, b = st.columns([2, 1])
        with a:
            ui.show_chart(ch.daily_line(an.daily_sales(sales_f)), key="dash_daily")
        with b:
            ui.show_chart(ch.category_donut(an.category_summary(sales_f)), key="dash_donut")
        a, b = st.columns(2)
        with a:
            ui.show_chart(ch.monthly_bar(an.monthly_sales(sales_f)), key="dash_month")
        with b:
            if inv_f.empty:
                st.info(NO_INV)
            else:
                ui.show_chart(ch.share_compare(an.category_summary(sales_f), an.stock_by_dim(inv_f, "category")), key="dash_share")

    if INSIGHTS:
        ui.section("핵심 인사이트", "전체 해석은 '인사이트 & 추천' 탭에서 확인할 수 있습니다.")
        for it in INSIGHTS[:3]:
            ui.insight_card(it["kind"], it["title"], it["text"])


def render_sales() -> None:
    if sales_f.empty:
        st.info(NO_SALES)
    else:
        ui.section("판매 TOP 10", f"기간: {PERIOD_TXT}")
        a, b = st.columns(2)
        with a:
            ui.show_chart(ch.hbar(PERF.nlargest(10, "quantity"), "quantity", "label", "판매량 TOP 10", unit="개"), key="s_topq")
        with b:
            ui.show_chart(ch.hbar(PERF.nlargest(10, "revenue"), "revenue", "label", "매출액 TOP 10", unit="원", color="#555555"), key="s_topr")

        ui.section("카테고리별 매출 비교")
        cat = an.category_summary(sales_f)
        a, b = st.columns([3, 2])
        with a:
            ui.show_chart(ch.category_compare(cat), key="s_cat")
        with b:
            t = cat[["category", "sales_amount_krw", "quantity", "share", "margin", "avg_discount"]].copy()
            t.columns = ["카테고리", "매출액(원)", "판매수량", "매출비중", "이익률", "평균할인율"]
            for c in ["매출비중", "이익률", "평균할인율"]:
                t[c] = (t[c] * 100).round(1).astype(str) + "%"
            ui.show_df(t)

        ui.section("색상·사이즈별 판매 분석", "선택한 판매 기간과 카테고리·상품 필터를 반영합니다. 판매량과 매출 기여도를 함께 확인할 수 있습니다.")
        variant_cols = st.columns(2)
        color_sales = an.variant_sales_summary(sales_f, "color")
        size_sales = an.variant_sales_summary(sales_f, "size")
        with variant_cols[0]:
            ui.show_chart(ch.variant_sales_bar(color_sales, "color", "quantity"), key="s_color_qty")
        with variant_cols[1]:
            ui.show_chart(ch.variant_sales_bar(size_sales, "size", "quantity"), key="s_size_qty")

        variant_tables = st.columns(2)
        for col, summary, dimension, title in [
            (variant_tables[0], color_sales, "color", "색상별 판매 성과"),
            (variant_tables[1], size_sales, "size", "사이즈별 판매 성과"),
        ]:
            with col:
                st.markdown("**" + title + "**")
                view = summary.copy()
                view["share"] = (view["share"] * 100).round(1).astype(str) + "%"
                view["avg_discount"] = (view["avg_discount"] * 100).round(1).astype(str) + "%"
                view = view.rename(columns={dimension: "색상" if dimension == "color" else "사이즈", "quantity": "판매수량", "revenue": "매출액(원)", "orders": "거래건수", "share": "매출비중", "avg_discount": "평균할인율"})
                ui.show_df(view)
        ui.download_csv(color_sales.rename(columns={"color": "색상"}), "색상별 판매 분석 CSV 다운로드", "color_sales.csv", "dl_color_sales")
        ui.download_csv(size_sales.rename(columns={"size": "사이즈"}), "사이즈별 판매 분석 CSV 다운로드", "size_sales.csv", "dl_size_sales")

        ui.section("할인율과 판매량의 관계", "할인 여부에 따라 건당 판매 수량이 달라지는지 확인합니다. (상관관계이며 인과관계를 의미하지는 않습니다.)")
        a, b = st.columns(2)
        with a:
            ui.show_chart(ch.discount_bar(an.discount_effect(sales_f)), key="s_disc1")
        with b:
            ui.show_chart(ch.discount_scatter(PERF), key="s_disc2")

        ui.section("판매 부진 상품", f"선택 기간 판매량이 낮은 하위 {SLOW_N}개 상품과 현재 재고입니다. 재고가 많다면 소진 전략이 필요합니다.")
        slow = an.slow_sellers(PERF, PS if not PS.empty else pd.DataFrame({"product_code": [], "stock": []}), SLOW_N)
        a, b = st.columns([2, 3])
        with a:
            ui.show_chart(ch.hbar(slow, "quantity", "label", "판매 수량 하위", unit="개", color="#7a7a7a", height=max(300, 28 * len(slow) + 80)), key="s_slow")
        with b:
            slow_tbl = ko(slow, ["label", "category", "quantity", "revenue", "stock"])
            ui.show_df(slow_tbl)
            ui.download_csv(slow_tbl, "판매 부진 상품 CSV 다운로드", "slow_sellers.csv", "dl_slow")

        # 선택한 기간과 필터를 반영한 판매 데이터 해석
        sales_insight_titles = {"베스트셀러", "카테고리 기여도", "월별 추이", "요일별 패턴", "할인 효과"}
        sales_insights = [item for item in INSIGHTS if item["title"] in sales_insight_titles]
        ui.section("판매 분석 해석", "현재 선택한 판매 기간·카테고리·색상·사이즈 조건을 기준으로 주요 결과를 자동 설명합니다.")
        if sales_insights:
            for item in sales_insights:
                ui.insight_card(item["kind"], item["title"], item["text"])
        else:
            st.info("선택한 조건에서 설명할 만한 판매 패턴이 충분하지 않습니다. 조회 기간이나 필터를 넓혀 보세요.")

    ui.section("날짜별 매출 검색", "사이드바의 카테고리·색상·사이즈·상품 검색 조건은 적용되며, 판매 기간 필터와는 별개로 조회합니다.")
    dsel = st.date_input("조회할 날짜 또는 기간", value=(DMAX, DMAX), min_value=DMIN, max_value=DMAX, key="date_search")
    if isinstance(dsel, (tuple, list)):
        s0 = dsel[0]
        s1 = dsel[1] if len(dsel) > 1 else dsel[0]
    else:
        s0 = s1 = dsel
    found = sales_nd[(sales_nd["sale_date"] >= pd.Timestamp(s0)) & (sales_nd["sale_date"] < pd.Timestamp(s1) + pd.Timedelta(days=1))]
    m = st.columns(3)
    m[0].metric("매출액", an.won(found["sales_amount_krw"].sum()))
    m[1].metric("판매 수량", f"{int(found['quantity'].sum()):,}개")
    m[2].metric("거래 건수", f"{len(found):,}건")
    if found.empty:
        st.info("해당 날짜에는 판매 내역이 없습니다.")
    else:
        tbl = found.assign(sale_date=found["sale_date"].dt.strftime("%Y-%m-%d"), discount_rate=(found["discount_rate"] * 100).round().astype(int).astype(str) + "%")
        tbl = ko(tbl, ["sale_date", "transaction_id", "label", "category", "color", "size", "quantity", "discount_rate", "sales_amount_krw"])
        ui.show_df(tbl)
        ui.download_csv(tbl, "검색 결과 CSV 다운로드", f"sales_{s0}_{s1}.csv", "dl_date")


def render_inventory() -> None:
    if inv_f.empty:
        st.info(NO_INV)
        return
    st.markdown(
        f'<div class="fi-cap">재고 분석은 inventory.csv의 전체 기간({DMIN} ~ {DMAX}) 기준이며, 사이드바의 판매 기간 필터와 무관합니다. '
        "카테고리·색상·사이즈·상품 검색은 적용됩니다.</div>",
        unsafe_allow_html=True,
    )
    tot_turn = PS["sold"].sum() / PS["avg_stock"].sum() if PS["avg_stock"].sum() else 0
    k = st.columns(5)
    with k[0]:
        ui.kpi_card("전체 재고 수량", f"{KPI['total_stock']:,}개")
    with k[1]:
        ui.kpi_card("재고 옵션 수", f"{len(inv_f):,}개", "색상×사이즈")
    with k[2]:
        ui.kpi_card("재고 부족 옵션", f"{KPI['low_options']:,}개", f"전체의 {KPI['low_options'] / len(inv_f):.1%}", alert=KPI["low_options"] > 0)
    with k[3]:
        ui.kpi_card("품절 옵션", f"{KPI['soldout_options']:,}개", alert=KPI["soldout_options"] > 0)
    with k[4]:
        ui.kpi_card("전체 재고 회전율", f"{tot_turn:.2f}회", "판매량 ÷ 평균재고")

    ui.section("전체 재고 현황")
    a, b = st.columns([2, 3])
    with a:
        g = an.stock_by_dim(inv_f, "category").sort_values("stock", ascending=False)
        ui.show_chart(ch.stock_bar(g, "category", "카테고리별 재고 · 부족 옵션"), key="i_cat")
    with b:
        t = PS.copy()
        t["turnover"] = t["turnover"].round(2)
        t["cover_days"] = t["cover_days"].round(0)
        tbl = ko(t.sort_values("stock", ascending=False), ["product_code", "label", "category", "opening", "replenished", "sold", "stock", "low_options", "turnover", "sell_through", "cover_days"])
        ui.show_df(tbl)
        ui.download_csv(tbl, "상품별 재고 현황 CSV 다운로드", "stock_summary.csv", "dl_stock")

    ui.section("재고 부족 상품 알림", "현재고가 재주문 기준(reorder_level) 이하인 옵션입니다. 권장 보충 수량 = 목표 일수 판매 예상량 + 안전재고 − 현재고")
    plan = an.replenishment_plan(inv_f, PERIOD_DAYS, TARGET_DAYS)
    if plan.empty:
        st.success("재고 부족 옵션이 없습니다.")
    else:
        so = int(plan["is_soldout"].sum())
        st.error(f"재고 부족 옵션 {len(plan):,}개 (품절 {so:,}개) — 판매 속도가 빠른 옵션부터 보충이 필요합니다.")
        tbl = ko(plan, ["status", "label", "color", "size", "stock_qty", "reorder_level", "sold_qty_in_period", "recommended_qty"])
        ui.show_df(tbl)
        ui.download_csv(tbl, "재고 부족·보충 권장 CSV 다운로드", "low_stock_plan.csv", "dl_plan")

    ui.section("색상별 · 사이즈별 재고")
    a, b = st.columns(2)
    with a:
        gc = an.stock_by_dim(inv_f, "color").sort_values("stock", ascending=False)
        ui.show_chart(ch.stock_bar(gc, "color", "색상별 재고 · 부족 옵션"), key="i_color")
    with b:
        gs = an.stock_by_dim(inv_f, "size")
        order = sorted(gs["size"].unique(), key=size_sort_key)
        ui.show_chart(ch.stock_bar(gs, "size", "사이즈별 재고 · 부족 옵션", order), key="i_size")
    st.caption("사이즈 체계가 다릅니다: 팬츠 30~34, 상의·아우터 95~105. 카테고리 필터를 함께 쓰면 더 정확히 볼 수 있습니다.")

    ui.section("색상·사이즈별 판매율", "판매율 = 기간 판매량 ÷ (기초재고 + 입고량). 이 지표는 inventory.csv에 기록된 전체 기준 기간을 사용합니다.")
    stock_cols = st.columns(2)
    for col, dimension, title in [
        (stock_cols[0], "color", "색상별 판매율 및 재고"),
        (stock_cols[1], "size", "사이즈별 판매율 및 재고"),
    ]:
        with col:
            summary = an.variant_stock_summary(inv_f, dimension)
            view = summary.copy()
            view["sell_through"] = (view["sell_through"] * 100).round(1).astype(str) + "%"
            view = view.rename(columns={dimension: "색상" if dimension == "color" else "사이즈", "stock": "현재재고", "sold": "기간판매량", "sell_through": "판매율", "options": "옵션수", "low_options": "부족옵션", "soldout": "품절옵션"})
            st.markdown("**" + title + "**")
            ui.show_df(view)


    ui.section("과잉 재고 상품", f"현재 판매 속도로 재고를 모두 소진하는 데 {COVER_DAYS}일 이상 걸리는 상품입니다. (기준은 사이드바에서 조정)")
    over = an.overstock(PS, COVER_DAYS)
    if over.empty:
        st.success("기준을 넘는 과잉 재고 상품이 없습니다.")
    else:
        o = over.copy()
        o["cover_days"] = o["cover_days"].round(0)
        a, b = st.columns([2, 3])
        with a:
            ui.show_chart(ch.hbar(o.dropna(subset=["cover_days"]).head(15), "cover_days", "label", "재고소진일수 상위", unit="일", color="#7a7a7a", height=max(300, 28 * min(len(o), 15) + 80)), key="i_over")
        with b:
            tbl = ko(o, ["label", "category", "stock", "sold", "cover_days"])
            ui.show_df(tbl)
            ui.download_csv(tbl, "과잉 재고 CSV 다운로드", "overstock.csv", "dl_over")

    ui.section("상품별 재고 회전율", "회전율 = 기간 판매량 ÷ 평균재고((기초재고+현재고)/2). 높을수록 재고가 빨리 팔립니다.")
    ui.show_chart(ch.turnover_bar(PS), key="i_turn")


def render_search() -> None:
    ui.section("상품 검색 결과", "사이드바의 상품명·상품 코드·카테고리·색상·사이즈 조건이 적용됩니다.")
    base = pf[["product_code", "product_name", "category", "list_price_krw"]].merge(
        PERF[["product_code", "quantity", "revenue"]], on="product_code", how="left"
    ).merge(PS[["product_code", "stock", "low_options"]] if not PS.empty else pd.DataFrame({"product_code": [], "stock": [], "low_options": []}), on="product_code", how="left")
    image_fields = [c for c in ["official_image_url", "official_product_url", "image_source"] if c in pf.columns]
    if image_fields:
        base = base.merge(pf[["product_code"] + image_fields], on="product_code", how="left")
    base = base.fillna({"quantity": 0, "revenue": 0, "stock": 0, "low_options": 0})
    for c in ["quantity", "revenue", "stock", "low_options"]:
        base[c] = base[c].astype(int)
    tbl = ko(base, ["product_code", "product_name", "category", "list_price_krw", "quantity", "revenue", "stock", "low_options"])
    st.caption(f"{len(base)}개 상품 · 판매 수량/매출은 선택 기간, 재고는 현재 기준")
    ui.show_df(tbl)
    ui.download_csv(tbl, "상품 검색 결과 CSV 다운로드", "product_search.csv", "dl_search")

    ui.section("상품 카탈로그", "공식 이미지가 확인된 상품은 사진을 표시합니다. 미확인 상품에는 임의 이미지를 사용하지 않습니다.")
    gallery_cols = st.columns(3)
    for i, (_, product) in enumerate(base.iterrows()):
        with gallery_cols[i % 3]:
            with st.container(border=True):
                image_url = str(product.get("official_image_url", "") or "").strip()
                product_url = str(product.get("official_product_url", "") or "").strip()
                if image_url.startswith("https://"):
                    try:
                        st.image(image_url, use_container_width=True)
                    except Exception:
                        st.markdown('<div class="fi-product-placeholder"><div class="mark">SOLID</div><div class="sub">IMAGE UNAVAILABLE</div></div>', unsafe_allow_html=True)
                else:
                    st.markdown('<div class="fi-product-placeholder"><div class="mark">FASHION</div><div class="sub">OFFICIAL IMAGE PENDING</div></div>', unsafe_allow_html=True)
                st.markdown("**" + str(product["product_name"]) + "**")
                st.caption(str(product["category"]) + " · " + str(product["product_code"]))
                st.markdown("**" + an.won(product["list_price_krw"]) + "**")
                st.caption(f"판매 {int(product['quantity']):,}개 · 재고 {int(product['stock']):,}개")
                host = urlparse(product_url).hostname or ""
                if host == "solidhomme.com" or host.endswith(".solidhomme.com"):
                    st.link_button("공식 상품 페이지", product_url, use_container_width=True)

    ui.section("상품 상세")
    labels = dict(zip(pf["product_code"], pf["label"] + "  [" + pf["product_code"] + "]"))
    pick = st.selectbox("상품 선택", list(labels.keys()), format_func=lambda c: labels[c])
    row = pf[pf["product_code"] == pick].iloc[0]
    detail_image, detail_info = st.columns([1, 2])
    image_url = str(row.get("official_image_url", "") or "").strip()
    product_url = str(row.get("official_product_url", "") or "").strip()
    if image_url.startswith("https://"):
        try:
            detail_image.image(image_url, use_container_width=True)
        except Exception:
            detail_image.markdown('<div class="fi-product-placeholder"><div class="mark">SOLID</div><div class="sub">IMAGE UNAVAILABLE</div></div>', unsafe_allow_html=True)
    else:
        detail_image.markdown('<div class="fi-product-placeholder"><div class="mark">FASHION</div><div class="sub">OFFICIAL IMAGE PENDING</div></div>', unsafe_allow_html=True)
    with detail_info:
        c = st.columns(4)
        c[0].metric("정가", an.won(row["list_price_krw"]))
        c[1].metric("원가(가상)", an.won(row["unit_cost_krw"]))
        c[2].metric("카테고리", row["category"])
        c[3].metric("셋업 짝", row["setup_pair"] if "setup_pair" in row.index else "-")
        source = str(row.get("image_source", "") or "").strip()
        if source:
            st.caption("이미지 출처: " + source)
        host = urlparse(product_url).hostname or ""
        if host == "solidhomme.com" or host.endswith(".solidhomme.com"):
            st.link_button("솔리드옴므 공식 상품 페이지 열기", product_url)
    opt = inv_f[inv_f["product_code"] == pick].copy()
    a, b = st.columns([3, 2])
    with a:
        st.markdown("**색상·사이즈별 재고**")
        if opt.empty:
            st.info(NO_INV)
        else:
            opt["상태"] = opt.apply(lambda r: "품절" if r["is_soldout"] else ("부족" if r["is_low"] else "정상"), axis=1)
            opt["_s"] = opt["size"].map(lambda s: size_sort_key(s)[1] if size_sort_key(s)[0] == 0 else 0)
            opt = opt.sort_values(["color", "_s"])
            ui.show_df(opt[["color", "size", "stock_qty", "reorder_level", "sold_qty_in_period", "상태"]].rename(columns=KO))
    with b:
        sp = sales_f[sales_f["product_code"] == pick]
        if sp.empty:
            st.info("선택 기간에 이 상품의 판매 내역이 없습니다.")
        else:
            ui.show_chart(ch.product_trend(sp, row["product_name"]), key="p_trend")


ACTIONS = {
    "보충 우선 (판매↑ 재고↓)": "잘 팔리는데 재고가 적습니다. 가장 먼저 추가 발주·보충하세요.",
    "유지 (판매↑ 재고↑)": "잘 팔리고 재고도 충분합니다. 현재 운영을 유지하세요.",
    "할인·소진 검토 (판매↓ 재고↑)": "덜 팔리는데 재고가 많습니다. 추가 발주를 멈추고 프로모션·셋업 묶음 판매를 검토하세요.",
    "신중 재주문 (판매↓ 재고↓)": "재고는 적지만 수요도 약합니다. 재주문 전 수요를 확인하고 소량만 발주하세요.",
}


def render_insights() -> None:
    ui.section("매장 운영 리포트", f"분석 기간 {PERIOD_TXT} · 현재 선택한 필터 기준")
    report = an.daily_operations_report(sales_f, inv_f, pf, FORECAST)
    m = st.columns(4)
    m[0].metric("조회 기간 매출", an.won(report["sales"]))
    m[1].metric("판매 수량", f"{report['quantity']:,}개")
    m[2].metric("거래 건수", f"{report['orders']:,}건")
    m[3].metric("평균 거래 금액", an.won(report["average_order"]))
    m2 = st.columns(4)
    m2[0].metric("재고 부족 옵션", f"{report['low_options']:,}개")
    m2[1].metric("품절 옵션", f"{report['soldout_options']:,}개")
    m2[2].metric("단기 소진 위험", f"{report['urgent_options']:,}개")
    m2[3].metric("예측 기준 권장 보충", f"{report['recommended_qty']:,}개")
    if report["best_product"]:
        bp = report["best_product"]
        st.success(f"베스트셀러: {bp['label']} · {int(bp['quantity']):,}개 판매 · 매출 {an.won(bp['revenue'])}")
    st.markdown("#### 오늘 우선 실행할 업무")
    st.caption("아래 업무는 조회 기간의 판매 데이터와 현재 재고를 바탕으로 자동 정렬한 참고 제안입니다.")
    ui.show_df(report["actions"], height=min(300, 45 + 42 * len(report["actions"])))
    ui.download_csv(report["actions"], "매장 운영 업무 목록 CSV 다운로드", "store_operations_actions.csv", "dl_ops_actions")
    if not report["slow_products"].empty:
        with st.expander("재고는 있지만 조회 기간 판매가 없는 상품"):
            ui.show_df(report["slow_products"].rename(columns={"product_code": "상품코드", "label": "상품명", "stock": "현재고", "sold": "기간판매량"}))
    ui.section("자동 분석 결과", "현재 필터 조건의 데이터를 바탕으로 자동 생성한 해석입니다.")
    if not INSIGHTS:
        st.info("해석할 데이터가 부족합니다.")
    else:
        a, b = st.columns(2)
        for i, it in enumerate(INSIGHTS):
            with (a if i % 2 == 0 else b):
                ui.insight_card(it["kind"], it["title"], it["text"])
        ins_df = pd.DataFrame(INSIGHTS)[["title", "text"]].rename(columns={"title": "구분", "text": "분석 내용"})
        ui.download_csv(ins_df, "인사이트 CSV 다운로드", "insights.csv", "dl_ins")

    if PS.empty:
        return
    ui.section("판매량 × 재고 기반 상품 추천", "판매량과 재고를 각각 중앙값과 비교해 4가지로 분류합니다. (재고 분석 기준: 전체 기간)")
    q = an.product_quadrants(PS)
    ui.show_chart(ch.quadrant_scatter(q), key="r_quad")
    cols = st.columns(2)
    for i, (seg, msg) in enumerate(ACTIONS.items()):
        sub = q[q["segment"] == seg].sort_values("sold", ascending=False)
        with cols[i % 2]:
            st.markdown(f"**{seg}** · {len(sub)}개")
            st.caption(msg)
            if len(sub):
                ui.show_df(ko(sub, ["label", "category", "sold", "stock"]), height=min(300, 38 + 35 * len(sub)))
    rec = ko(q.sort_values(["segment", "sold"], ascending=[True, False]), ["product_code", "label", "category", "sold", "stock", "segment"])
    ui.download_csv(rec, "상품 추천 분류 CSV 다운로드", "product_recommendation.csv", "dl_rec")

    ui.section("우선 보충 목록 TOP 15", f"목표 {TARGET_DAYS}일 판매 예상량 기준 (사이드바에서 조정)")
    plan = an.replenishment_plan(inv_f, PERIOD_DAYS, TARGET_DAYS)
    if plan.empty:
        st.success("보충이 필요한 옵션이 없습니다.")
    else:
        ui.show_df(ko(plan.head(15), ["status", "label", "color", "size", "stock_qty", "sold_qty_in_period", "recommended_qty"]))

    ui.section("수요 예측 & 재고 위험", f"기준일 {FORECAST_AS_OF:%Y-%m-%d} · 최근 56일 판매 속도(+최근 7일 20%) 기반 · 목표 재고 {TARGET_DAYS}일")
    st.caption("예측은 최근 판매 추세를 이용한 참고용 기준선입니다. 계절성·행사·날씨·신상품 효과를 학습한 머신러닝 예측은 아니며, 판매·재고 데이터는 실습용 가상 데이터입니다.")
    if FORECAST.empty:
        st.info("예측할 재고 옵션이 없습니다.")
    else:
        urgent = int(FORECAST["risk"].isin(["품절", "7일 내 소진 위험", "14일 내 소진 위험"]).sum())
        replenish = int(FORECAST["recommended_qty"].sum())
        m = st.columns(3)
        m[0].metric("긴급 재고 위험 옵션", f"{urgent:,}개")
        m[1].metric("권장 보충 수량", f"{replenish:,}개")
        m[2].metric("예측 대상 옵션", f"{len(FORECAST):,}개")
        left, right = st.columns([3, 2])
        with left:
            if (FORECAST["forecast_30d"] > 0).any():
                ui.show_chart(ch.forecast_demand_bar(FORECAST), key="forecast_demand")
            else:
                st.info("최근 28일 판매 기록이 없어 예상 수요 차트를 만들 수 없습니다.")
        with right:
            risk_counts = FORECAST["risk"].value_counts().rename_axis("risk").reset_index(name="options")
            ui.show_df(risk_counts.rename(columns={"risk": "재고 위험", "options": "옵션 수"}), height=300)
        view = FORECAST.sort_values(["recommended_qty", "forecast_30d"], ascending=False)
        ui.show_df(ko(view, ["label", "product_code", "color", "size", "stock_qty", "recent7_qty", "recent28_qty", "recent56_qty", "forecast_7d", "forecast_30d", "cover_days", "recommended_qty", "risk", "confidence"]))
        ui.download_csv(view, "수요 예측·재고 위험 CSV 다운로드", "demand_forecast.csv", "dl_forecast")

    ui.section("셋업 연관 판매 분석", "등록된 상·하의 매칭 정보를 바탕으로 판매 균형과 동반 판매 흐름을 비교합니다.")
    pair_sales = SALES[
        (SALES["sale_date"] >= pd.Timestamp(d0))
        & (SALES["sale_date"] < pd.Timestamp(d1) + pd.Timedelta(days=1))
    ]
    if sel_color:
        pair_sales = pair_sales[pair_sales["color"].isin(sel_color)]
    if sel_size:
        pair_sales = pair_sales[pair_sales["size"].isin(sel_size)]
    pair_summary = an.setup_pair_summary(pair_sales, PRODUCTS)
    if pair_summary.empty:
        st.info("선택한 기간과 조건에서 분석할 셋업 매칭 상품이 없습니다.")
    else:
        total_pair_qty = int(pair_summary["upper_qty"].sum() + pair_summary["lower_qty"].sum())
        unbalanced = int((pair_summary["qty_gap"] > 0).sum())
        k = st.columns(3)
        k[0].metric("분석 셋업 조합", f"{len(pair_summary):,}개")
        k[1].metric("매칭 상품 판매량 합계", f"{total_pair_qty:,}개")
        k[2].metric("판매량 차이 발생 조합", f"{unbalanced:,}개")
        st.caption("판매량 차이는 상·하의 각각의 판매 수량 비교입니다. 실제 세트 구매율이나 동시 구매율을 의미하지 않습니다.")
        ui.show_chart(ch.setup_pair_bar(pair_summary), key="setup_pair_sales")
        display_pairs = pair_summary.rename(columns=KO)
        ui.show_df(display_pairs, height=min(520, 42 + 38 * len(display_pairs)))
        ui.download_csv(display_pairs, "셋업 연관 판매 분석 CSV 다운로드", "setup_pair_analysis.csv", "dl_setup_pair")
        st.info("데이터 한계: 현재 sales.csv는 거래번호(transaction_id)가 상품 행마다 고유해 한 거래에서 상의와 하의를 함께 구매했는지 확인할 수 없습니다. 따라서 '동일 날짜·색상 동반 판매일'은 같은 날짜와 색상에 양쪽 상품 판매가 모두 있었는지를 나타내는 참고 지표이며, 실제 세트 구매 실적이 아닙니다. 실제 연관 구매율을 계산하려면 한 거래번호에 여러 상품 행이 연결된 POS 데이터가 필요합니다.")


tabs = st.tabs(["대시보드", "판매 분석", "재고 분석", "상품 검색", "인사이트 & 추천"])
for tab, fn in zip(tabs, [render_dashboard, render_sales, render_inventory, render_search, render_insights]):
    with tab:
        fn()

st.markdown("---")
st.caption("※ 상품코드·상품명은 솔리드옴므 26FW 목록을 참고했으며, 판매·재고·할인율·가격·원가는 분석 실습용 가상 데이터입니다. © FASHION INSIGHT")
