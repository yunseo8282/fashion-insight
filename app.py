
import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(
    page_title="FASHION INSIGHT",
    page_icon="👔",
    layout="wide"
)

st.title("👔 FASHION INSIGHT")
st.subheader("의류 판매 및 재고 분석 대시보드")

# 데이터 불러오기
@st.cache_data
def load_data():
    products = pd.read_csv("products.csv")
    sales = pd.read_csv("sales.csv")
    inventory = pd.read_csv("inventory.csv")

    sales["sale_date"] = pd.to_datetime(sales["sale_date"])

    return products, sales, inventory

try:
    products, sales, inventory = load_data()

    # 상품 정보 결합
    sales = sales.merge(
        products[["product_code", "product_name", "category"]],
        on="product_code",
        how="left"
    )

    # 사이드바 필터
    st.sidebar.header("검색 및 필터")

    categories = ["전체"] + sorted(
        products["category"].dropna().unique().tolist()
    )

    selected_category = st.sidebar.selectbox(
        "상품 카테고리",
        categories
    )

    search = st.sidebar.text_input("상품명 검색")

    filtered = sales.copy()

    if selected_category != "전체":
        filtered = filtered[
            filtered["category"] == selected_category
        ]

    if search:
        filtered = filtered[
            filtered["product_name"].str.contains(
                search, case=False, na=False
            )
        ]

    # 주요 지표
    total_sales = filtered["sales_amount_krw"].sum()
    total_quantity = filtered["quantity"].sum()
    product_count = products["product_code"].nunique()
    total_stock = inventory["stock_qty"].sum()

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("총 매출액", f"{total_sales:,.0f}원")
    c2.metric("판매 수량", f"{total_quantity:,}개")
    c3.metric("상품 종류", f"{product_count:,}개")
    c4.metric("현재 재고", f"{total_stock:,}개")

    st.divider()

    # 매출 분석
    st.subheader("📊 매출 분석")

    col1, col2 = st.columns(2)

    with col1:
        daily = (
            filtered.groupby("sale_date")["sales_amount_krw"]
            .sum()
            .reset_index()
        )

        fig = px.line(
            daily,
            x="sale_date",
            y="sales_amount_krw",
            title="일별 매출 추이"
        )

        st.plotly_chart(fig, use_container_width=True)

    with col2:
        category_sales = (
            filtered.groupby("category")["sales_amount_krw"]
            .sum()
            .reset_index()
        )

        fig = px.pie(
            category_sales,
            names="category",
            values="sales_amount_krw",
            title="카테고리별 매출 비중"
        )

        st.plotly_chart(fig, use_container_width=True)

    # 인기 상품
    st.subheader("🏆 인기 상품 TOP 10")

    top_products = (
        filtered.groupby("product_name")["quantity"]
        .sum()
        .sort_values(ascending=False)
        .head(10)
        .reset_index()
    )

    st.dataframe(top_products, use_container_width=True)

    # 재고 분석
    st.divider()
    st.subheader("📦 재고 분석")

    stock = inventory.merge(
        products[["product_code", "product_name", "category"]],
        on="product_code",
        how="left"
    )

    low_stock = stock[
        stock["stock_qty"] <= stock["reorder_level"]
    ]

    st.metric("재고 부족 옵션 수", f"{len(low_stock):,}개")

    st.dataframe(
        low_stock[
            ["product_name", "color", "size", "stock_qty", "reorder_level"]
        ],
        use_container_width=True
    )

    # 상품 검색 결과
    st.divider()
    st.subheader("🔎 상품 검색 결과")

    st.dataframe(
        filtered[
            ["sale_date", "product_name", "category",
             "quantity", "sales_amount_krw"]
        ],
        use_container_width=True
    )

    st.caption("※ 본 프로젝트의 판매 및 재고 수치는 분석 실습용 가상 데이터입니다.")

except Exception as e:
    st.error(f"데이터를 불러오는 중 오류가 발생했습니다: {e}")
    st.info("CSV 파일 3개가 app.py와 같은 폴더에 있는지 확인하세요.")
