"""Plotly 차트 생성 (화이트·블랙·그레이 톤)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

INK = "#111111"
MID = "#7a7a7a"
LIGHT = "#d0d0d0"
ALERT = "#555555"
GRAYS = ["#111111", "#3a3a3a", "#5f5f5f", "#858585", "#a8a8a8", "#c8c8c8", "#e2e2e2"]
FONT = "Noto Sans KR, Helvetica Neue, Arial, sans-serif"

SEGMENT_COLORS = {
    "보충 우선 (판매↑ 재고↓)": "#111111",
    "유지 (판매↑ 재고↑)": INK,
    "할인·소진 검토 (판매↓ 재고↑)": "#555555",
    "신중 재주문 (판매↓ 재고↓)": "#a0a0a0",
}


def _style(fig: go.Figure, title: str | None = None, height: int = 340, legend: bool = False) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, x=0, font=dict(size=14, color=INK)) if title else None,
        height=height,
        margin=dict(l=20, r=20, t=72 if title else 24, b=72 if legend else 55),
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family=FONT, color=INK, size=12),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="top", y=-0.12, x=0, font=dict(size=10)),
        hoverlabel=dict(font_family=FONT),
    )
    fig.update_xaxes(showgrid=False, linecolor=LIGHT, ticks="outside", tickcolor=LIGHT, automargin=True, tickfont=dict(size=10))
    fig.update_yaxes(gridcolor="#eeeeee", zeroline=False, automargin=True, tickfont=dict(size=10))
    return fig


def daily_line(daily: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(x=daily["sale_date"], y=daily["sales_amount_krw"], name="일 매출", marker_color=LIGHT, hovertemplate="%{x|%Y-%m-%d}<br>%{y:,.0f}원<extra></extra>")
    fig.add_scatter(x=daily["sale_date"], y=daily["ma7"], name="7일 이동평균", mode="lines", line=dict(color=INK, width=2.5), hovertemplate="%{x|%Y-%m-%d}<br>%{y:,.0f}원<extra></extra>")
    fig.update_yaxes(tickformat=",")
    fig.update_xaxes(nticks=8, tickformat="%m-%d", tickangle=-30)
    return _style(fig, "일별 매출 추이", legend=True)


def monthly_bar(mon: pd.DataFrame) -> go.Figure:
    fig = px.bar(mon, x="month", y="sales_amount_krw")
    fig.update_traces(marker_color=INK, hovertemplate="%{x}<br>%{y:,.0f}원<extra></extra>")
    fig.update_yaxes(title=None, tickformat=",")
    fig.update_xaxes(title=None, type="category", tickangle=-35)
    return _style(fig, "월별 매출 추이")


def category_donut(cat: pd.DataFrame) -> go.Figure:
    fig = go.Figure(
        go.Pie(
            labels=cat["category"], values=cat["sales_amount_krw"], hole=0.58, sort=False,
            marker=dict(colors=GRAYS[: len(cat)] if len(cat) <= len(GRAYS) else GRAYS * 3, line=dict(color="white", width=2)),
            textinfo="label+percent", textposition="inside", hovertemplate="%{label}<br>%{value:,.0f}원 (%{percent})<extra></extra>",
        )
    )
    fig.update_layout(uniformtext_minsize=9, uniformtext_mode="hide")
    return _style(fig, "카테고리별 매출 비중", height=340)


def hbar(df: pd.DataFrame, x: str, y: str, title: str, unit: str = "", color: str = INK, height: int = 380) -> go.Figure:
    d = df.sort_values(x, ascending=False)
    fig = go.Figure(go.Bar(x=d[x], y=d[y], orientation="h", marker_color=color, text=[f"{v:,.0f}{unit}" for v in d[x]], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}<br>%{x:,.0f}" + unit + "<extra></extra>"))
    fig.update_yaxes(autorange="reversed", title=None)
    fig.update_xaxes(title=None, showgrid=False, showticklabels=False)
    _style(fig, title, height=height)
    fig.update_layout(margin=dict(l=10, r=100, t=50, b=20))
    fig.update_yaxes(automargin=True)
    return fig


def category_compare(cat: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(x=cat["category"], y=cat["sales_amount_krw"], name="매출액", marker_color=INK, yaxis="y", hovertemplate="%{x}<br>매출 %{y:,.0f}원<extra></extra>")
    fig.add_scatter(x=cat["category"], y=cat["quantity"], name="판매 수량", mode="lines+markers", marker=dict(color=ALERT, size=8), line=dict(color=ALERT, width=2), yaxis="y2",
                    hovertemplate="%{x}<br>%{y:,.0f}개<extra></extra>")
    fig.update_layout(yaxis=dict(tickformat=","), yaxis2=dict(overlaying="y", side="right", showgrid=False, title="판매 수량(개)"))
    fig.update_xaxes(tickangle=-30)
    return _style(fig, "카테고리별 매출액 · 판매 수량", legend=True)


def share_compare(cat_sales: pd.DataFrame, stock_cat: pd.DataFrame) -> go.Figure:
    """카테고리별 매출 비중 vs 재고 비중 (매출·재고 통합 비교)."""
    a = cat_sales[["category", "sales_amount_krw"]].rename(columns={"sales_amount_krw": "v"})
    b = stock_cat[["category", "stock"]].rename(columns={"stock": "v"})
    m = a.rename(columns={"v": "sales"}).merge(b.rename(columns={"v": "stock"}), on="category", how="outer").fillna(0)
    m["매출 비중"] = m["sales"] / m["sales"].sum() * 100 if m["sales"].sum() else 0
    m["재고 비중"] = m["stock"] / m["stock"].sum() * 100 if m["stock"].sum() else 0
    m = m.sort_values("매출 비중", ascending=False)
    long = m.melt(id_vars="category", value_vars=["매출 비중", "재고 비중"], var_name="구분", value_name="비중(%)")
    fig = px.bar(long, x="category", y="비중(%)", color="구분", barmode="group", color_discrete_map={"매출 비중": INK, "재고 비중": LIGHT})
    fig.update_traces(hovertemplate="%{x}<br>%{fullData.name}: %{y:.1f}%<extra></extra>")
    fig.update_xaxes(title=None)
    fig.update_yaxes(title=None)
    fig.update_xaxes(tickangle=-30)
    return _style(fig, "카테고리별 매출 비중 vs 재고 비중", legend=True)


def quadrant_scatter(q: pd.DataFrame) -> go.Figure:
    fig = px.scatter(q, x="sold", y="stock", color="segment", color_discrete_map=SEGMENT_COLORS, hover_name="label",
                     hover_data={"sold": True, "stock": True, "segment": False}, labels={"sold": "기간 판매량(개)", "stock": "현재 재고(개)", "segment": "구분"})
    fig.update_traces(marker=dict(size=12, line=dict(width=1, color="white")))
    if q.attrs.get("median_sold") is not None:
        fig.add_vline(x=q.attrs["median_sold"], line_dash="dot", line_color=MID)
        fig.add_hline(y=q.attrs["median_stock"], line_dash="dot", line_color=MID)
    return _style(fig, "상품별 판매량 × 재고 (점선=중앙값)", height=420, legend=True)


def discount_bar(de: pd.DataFrame) -> go.Figure:
    fig = px.bar(de, x="label", y="avg_qty", custom_data=["orders", "quantity"])
    fig.update_traces(marker_color=INK, hovertemplate="%{x}<br>건당 평균 %{y:.2f}개<br>거래 %{customdata[0]}건 · 총 %{customdata[1]}개<extra></extra>")
    fig.update_xaxes(title=None)
    fig.update_xaxes(tickangle=-30)
    fig.update_yaxes(title=None, rangemode="tozero")
    return _style(fig, "할인율별 건당 평균 판매 수량")


def discount_scatter(perf: pd.DataFrame) -> go.Figure:
    d = perf[perf["quantity"] > 0].assign(discount_pct=lambda x: x["avg_discount"] * 100)
    fig = px.scatter(d, x="discount_pct", y="quantity", hover_name="label", color_discrete_sequence=[INK], labels={"discount_pct": "평균 할인율(%)", "quantity": "판매량(개)"})
    fig.update_traces(marker=dict(size=10, opacity=0.8))
    if len(d) >= 3 and d["discount_pct"].nunique() > 1:
        k, b = np.polyfit(d["discount_pct"], d["quantity"], 1)
        xs = np.array([d["discount_pct"].min(), d["discount_pct"].max()])
        fig.add_scatter(x=xs, y=k * xs + b, mode="lines", line=dict(color=ALERT, dash="dash"), name="추세선", hoverinfo="skip")
    return _style(fig, "상품별 평균 할인율 vs 판매량", legend=False)



def variant_sales_bar(summary: pd.DataFrame, dimension: str, metric: str = "quantity") -> go.Figure:
    """색상·사이즈별 판매량 또는 매출액을 보여준다."""
    if metric not in {"quantity", "revenue"}:
        raise ValueError("metric은 quantity 또는 revenue만 사용할 수 있습니다.")
    label = "판매 수량(개)" if metric == "quantity" else "매출액(원)"
    title = ("색상" if dimension == "color" else "사이즈") + "별 " + label
    d = summary.sort_values(metric, ascending=True)
    fig = go.Figure(go.Bar(
        x=d[metric], y=d[dimension], orientation="h",
        marker_color=INK,
        text=[f"{v:,.0f}" for v in d[metric]], textposition="outside", cliponaxis=False,
        hovertemplate="%{y}<br>" + label + ": %{x:,.0f}<extra></extra>",
    ))
    fig.update_xaxes(title=None, showgrid=False, showticklabels=False)
    fig.update_yaxes(title=None, automargin=True)
    return _style(fig, title, height=max(280, 38 * len(d) + 90))


def stock_bar(g: pd.DataFrame, dim: str, title: str, order: list | None = None) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(x=g[dim], y=g["stock"], name="현재 재고", marker_color=INK, hovertemplate="%{x}<br>현재 재고: %{y:,}개<extra></extra>")
    fig.add_bar(x=g[dim], y=g["low_options"], name="부족 옵션 수", marker_color=ALERT, hovertemplate="%{x}<br>부족 옵션: %{y:,}개<extra></extra>")
    fig.update_layout(barmode="group")
    fig.update_xaxes(title=None, type="category", categoryorder="array", categoryarray=order if order else list(g[dim]))
    fig.update_xaxes(tickangle=-30)
    fig.update_yaxes(title=None)
    return _style(fig, title, legend=True)


def turnover_bar(ps: pd.DataFrame, n: int = 30) -> go.Figure:
    d = ps.sort_values("turnover", ascending=False).head(n)
    return hbar(d, "turnover", "label", "상품별 재고 회전율 (판매량 ÷ 평균재고)", unit="회", height=max(340, 22 * len(d) + 80)).update_traces(
        text=[f"{v:.2f}회" for v in d["turnover"]], hovertemplate="%{y}<br>%{x:.2f}회<extra></extra>"
    )


def product_trend(sales_p: pd.DataFrame, name: str) -> go.Figure:
    d = sales_p.groupby("sale_date")["quantity"].sum().reset_index()
    fig = px.bar(d, x="sale_date", y="quantity", color_discrete_sequence=[INK])
    fig.update_xaxes(title=None)
    fig.update_yaxes(title="판매 수량(개)")
    return _style(fig, f"{name} 일별 판매 수량", height=280)



def forecast_demand_bar(forecast: pd.DataFrame, n: int = 12) -> go.Figure:
    """최근 추세 기준 30일 수요 상위 옵션."""
    d = forecast.sort_values("forecast_30d", ascending=False).head(n).copy()
    d["option"] = d["label"] + " · " + d["color"] + "/" + d["size"]
    fig = go.Figure(go.Bar(
        x=d["forecast_30d"], y=d["option"], orientation="h",
        marker_color=INK,
        text=[f"{v:,}개" for v in d["forecast_30d"]],
        textposition="outside", cliponaxis=False,
        hovertemplate="%{y}<br>예상 수요: %{x:,}개<extra></extra>",
    ))
    fig.update_yaxes(autorange="reversed", title=None, automargin=True)
    fig.update_xaxes(title="30일 예상 수요(개)", showgrid=False)
    return _style(fig, "옵션별 30일 예상 수요 TOP 12", height=max(340, 30 * len(d) + 100))



def setup_pair_bar(summary: pd.DataFrame, n: int = 10) -> go.Figure:
    """매칭 셋업 상·하의 판매 수량 비교."""
    d = summary.head(n).copy()
    fig = go.Figure()
    fig.add_trace(go.Bar(
        name="상의", x=d["upper_qty"], y=d["pair_id"], orientation="h",
        marker_color=INK, text=d["upper_qty"], textposition="auto",
        hovertemplate="%{y}<br>상의 판매: %{x:,}개<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        name="하의", x=d["lower_qty"], y=d["pair_id"], orientation="h",
        marker_color=MID, text=d["lower_qty"], textposition="auto",
        hovertemplate="%{y}<br>하의 판매: %{x:,}개<extra></extra>",
    ))
    fig.update_layout(barmode="group", legend_title=None)
    fig.update_yaxes(autorange="reversed", title=None, automargin=True)
    fig.update_xaxes(title="판매 수량(개)", showgrid=False)
    return _style(fig, "셋업 매칭 상품 판매량 비교", height=max(340, 42 * len(d) + 100), legend=True)
