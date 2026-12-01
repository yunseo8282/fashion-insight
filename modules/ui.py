"""Streamlit 공통 UI: 스타일(CSS), KPI 카드, 호환 래퍼."""
from __future__ import annotations

import html

import pandas as pd
import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@300;400;500;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stDataFrame { font-family: 'Noto Sans KR', 'Helvetica Neue', Arial, sans-serif; }
.block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1400px; }
h1, h2, h3 { letter-spacing: -0.01em; }
.fi-brand { max-width: 100%; white-space: normal; overflow-wrap: anywhere; font-size: clamp(1.25rem, 4vw, 2.1rem); font-weight: 700; letter-spacing: clamp(0.02em, 0.6vw, 0.12em); color: #111; margin: 0; line-height: 1.25; }
.fi-sub { max-width: 100%; overflow-wrap: anywhere; font-size: clamp(0.68rem, 2.5vw, 0.85rem); color: #6b6b6b; letter-spacing: clamp(0.015em, 0.25vw, 0.06em); line-height: 1.5; margin-top: 0.35rem; text-transform: uppercase; }
.fi-notice { border: 1px solid #111; background: #fafafa; padding: 0.55rem 0.9rem; font-size: 0.8rem; color: #333; margin: 0.9rem 0 1.2rem 0; }
.fi-notice b { background: #111; color: #fff; padding: 1px 7px; margin-right: 8px; font-weight: 500; font-size: 0.72rem; letter-spacing: 0.05em; }
.fi-card { border: 1px solid #e3e3e3; border-top: 3px solid #111; background: #fff; padding: 1rem 1.1rem; height: 100%; }
.fi-card.alert { border-top-color: #555555; }
.fi-card .l { font-size: 0.75rem; color: #6b6b6b; letter-spacing: 0.06em; text-transform: uppercase; }
.fi-card .v { font-size: 1.6rem; font-weight: 700; color: #111; margin-top: 0.25rem; line-height: 1.2; }
.fi-card .s { font-size: 0.75rem; color: #8a8a8a; margin-top: 0.2rem; }
.fi-section { font-size: 1.05rem; font-weight: 700; margin: 1.6rem 0 0.2rem 0; padding-bottom: 0.4rem; border-bottom: 1px solid #111; letter-spacing: 0.02em; }
.fi-cap { font-size: 0.78rem; color: #7a7a7a; margin: 0.35rem 0 0.8rem 0; }
.fi-insight { border-left: 3px solid #111; background: #f7f7f7; padding: 0.7rem 1rem; margin-bottom: 0.7rem; font-size: 0.88rem; line-height: 1.6; }
.fi-insight.bad { border-left-color: #111111; } .fi-insight.warn { border-left-color: #555555; } .fi-insight.good { border-left-color: #888888; }
.fi-insight .t { font-weight: 700; font-size: 0.8rem; letter-spacing: 0.05em; text-transform: uppercase; margin-bottom: 0.15rem; color: #111; }
section[data-testid="stSidebar"] { border-right: 1px solid #e3e3e3; }
[data-testid="stAlert"] { background: #f5f5f5; border: 1px solid #111; color: #111; }
[data-testid="stAlert"] svg { fill: #111; color: #111; }
button[data-baseweb="tab"] { font-weight: 500; letter-spacing: 0.02em; }

@media (max-width: 640px) {
  .block-container { padding: 1rem 0.75rem 2rem 0.75rem; }
  [data-testid="stHorizontalBlock"] { flex-direction: column; }
  [data-testid="stHorizontalBlock"] > [data-testid="column"] { width: 100% !important; flex: 1 1 100% !important; }
  .fi-brand { line-height: 1.35; }
  .fi-sub { margin-top: 0.45rem; }
  .fi-notice { line-height: 1.55; }
  .fi-section { margin-top: 1.25rem; }
  [data-testid="stTabs"] button { padding: 0.45rem 0.55rem; font-size: 0.78rem; }
}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def header() -> None:
    st.markdown('<p class="fi-brand">FASHION INSIGHT</p><p class="fi-sub">Sales &amp; Inventory Analytics · SOLID 26FW</p>', unsafe_allow_html=True)
    st.markdown(
        '<div class="fi-notice"><b>데이터 안내</b>상품코드·상품명은 솔리드옴므 26FW 상품 목록을 참고했으며, '
        "<u>판매량·재고·할인율·가격·원가는 모두 프로젝트용 가상 데이터</u>입니다. 실제 매장의 실적이 아닙니다.</div>",
        unsafe_allow_html=True,
    )


def section(title: str, caption: str | None = None) -> None:
    st.markdown(f'<div class="fi-section">{html.escape(title)}</div>', unsafe_allow_html=True)
    if caption:
        st.markdown(f'<div class="fi-cap">{html.escape(caption)}</div>', unsafe_allow_html=True)


def kpi_card(label: str, value: str, sub: str = "", alert: bool = False) -> None:
    cls = "fi-card alert" if alert else "fi-card"
    st.markdown(
        f'<div class="{cls}"><div class="l">{html.escape(label)}</div><div class="v">{html.escape(value)}</div>'
        f'<div class="s">{html.escape(sub)}</div></div>',
        unsafe_allow_html=True,
    )


def insight_card(kind: str, title: str, text: str) -> None:
    st.markdown(
        f'<div class="fi-insight {html.escape(kind)}"><div class="t">{html.escape(title)}</div>{html.escape(text)}</div>',
        unsafe_allow_html=True,
    )


# ---- Streamlit 버전 호환 래퍼 (use_container_width → width="stretch" 전환 대응) ----
def show_chart(fig, key: str | None = None) -> None:
    try:
        st.plotly_chart(fig, width="stretch", key=key, config={"responsive": True, "displayModeBar": False})
    except TypeError:
        st.plotly_chart(fig, use_container_width=True, key=key, config={"responsive": True, "displayModeBar": False})


def show_df(df: pd.DataFrame, **kwargs) -> None:
    try:
        st.dataframe(df, width="stretch", hide_index=True, **kwargs)
    except TypeError:
        st.dataframe(df, use_container_width=True, hide_index=True, **kwargs)


def download_csv(df: pd.DataFrame, label: str, file_name: str, key: str) -> None:
    """엑셀에서 한글이 깨지지 않도록 UTF-8-SIG로 내려받는다."""
    st.download_button(label, df.to_csv(index=False).encode("utf-8-sig"), file_name=file_name, mime="text/csv", key=key)
