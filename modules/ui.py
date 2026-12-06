"""Streamlit 공통 UI: 프리미엄 스타일(CSS), KPI 카드, 호환 래퍼."""
from __future__ import annotations

import html

import pandas as pd
import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Noto+Sans+KR:wght@300;400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stDataFrame {
  font-family: 'DM Sans', 'Noto Sans KR', 'Helvetica Neue', Arial, sans-serif;
}
.block-container { padding-top: 1.6rem; padding-bottom: 3.2rem; max-width: 1480px; }
h1, h2, h3 { letter-spacing: -0.025em; color: #171717; }
[data-testid="stAppViewContainer"] { background: #fbfbfa; }
[data-testid="stSidebar"] { background: #f5f5f3; border-right: 1px solid #e7e7e4; }
[data-testid="stSidebar"] > div:first-child { padding-top: 1.5rem; }
.fi-hero {
  background: #171717; color: #fff; padding: 1.55rem 1.8rem 1.4rem;
  margin: 0 0 1rem 0; border: 1px solid #171717;
  box-shadow: 0 8px 24px rgba(0,0,0,.06);
}
.fi-brand {
  max-width: 100%; white-space: normal; overflow-wrap: anywhere;
  font-family: 'DM Sans', 'Noto Sans KR', sans-serif;
  font-size: clamp(1.55rem, 4vw, 2.45rem); font-weight: 700;
  letter-spacing: .13em; color: #fff; margin: 0; line-height: 1.15;
}
.fi-sub {
  max-width: 100%; overflow-wrap: anywhere; font-size: .72rem;
  color: #c7c7c3; letter-spacing: .16em; line-height: 1.6;
  margin-top: .55rem; text-transform: uppercase;
}
.fi-hero-rule { width: 42px; height: 2px; background: #b8b8b2; margin-top: 1rem; }
.fi-notice {
  border: 1px solid #deded9; border-left: 3px solid #262626;
  background: #f4f4f1; padding: .7rem 1rem; font-size: .78rem;
  color: #50504c; margin: .85rem 0 1.35rem 0; line-height: 1.65;
}
.fi-notice b {
  background: #252525; color: #fff; padding: 2px 7px;
  margin-right: 8px; font-weight: 500; font-size: .68rem; letter-spacing: .08em;
}
.fi-card {
  border: 1px solid #e5e5e1; border-top: 2px solid #242424;
  background: #fff; padding: 1.05rem 1.15rem; min-height: 112px;
  height: 100%; box-shadow: 0 3px 12px rgba(0,0,0,.025);
}
.fi-card.alert { border-top-color: #777; background: #fafaf8; }
.fi-card .l { font-size: .7rem; color: #777771; letter-spacing: .09em; text-transform: uppercase; }
.fi-card .v { font-size: clamp(1.35rem, 2.4vw, 1.8rem); font-weight: 700; color: #191919; margin-top: .38rem; line-height: 1.2; letter-spacing: -.035em; }
.fi-card .s { font-size: .72rem; color: #92928c; margin-top: .35rem; line-height: 1.45; }
.fi-section {
  font-size: 1.02rem; font-weight: 700; color: #20201e;
  margin: 1.8rem 0 .25rem 0; padding-bottom: .55rem;
  border-bottom: 1px solid #cfcfca; letter-spacing: -.015em;
}
.fi-cap { font-size: .76rem; color: #85857f; margin: .4rem 0 .85rem 0; line-height: 1.55; }
.fi-insight {
  border: 1px solid #e5e5e1; border-left: 3px solid #333;
  background: #fff; padding: .8rem 1rem; margin-bottom: .7rem;
  font-size: .84rem; line-height: 1.7; color: #4a4a46;
}
.fi-insight.bad { border-left-color: #292929; }
.fi-insight.warn { border-left-color: #777; }
.fi-insight.good { border-left-color: #aaa; }
.fi-product-placeholder {
  aspect-ratio: 4 / 5; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: .5rem;
  background: linear-gradient(145deg, #f0f0ed, #fafaf8);
  border: 1px solid #e5e5e1; color: #777770; text-align: center;
}
.fi-product-placeholder .mark {
  font-family: 'DM Sans', sans-serif; font-size: 1.45rem;
  font-weight: 700; letter-spacing: .16em; color: #333;
}
.fi-product-placeholder .sub {
  font-size: .62rem; letter-spacing: .13em; color: #999;
}
.fi-product-meta { font-size: .72rem; color: #777; letter-spacing: .04em; }
.fi-insight .t {
  font-weight: 700; font-size: .72rem; letter-spacing: .08em;
  text-transform: uppercase; margin-bottom: .22rem; color: #222;
}
button[data-baseweb="tab"] {
  font-weight: 600; letter-spacing: .015em; color: #777;
}
button[data-baseweb="tab"][aria-selected="true"] {
  color: #171717; border-bottom-color: #171717;
}
[data-testid="stDownloadButton"] button, [data-testid="stButton"] button {
  border: 1px solid #292929; border-radius: 2px;
  background: #242424; color: #fff; font-weight: 500;
}
[data-testid="stDownloadButton"] button:hover, [data-testid="stButton"] button:hover {
  border-color: #555; background: #444; color: #fff;
}
[data-testid="stAlert"] { background: #f5f5f2; border: 1px solid #d9d9d3; color: #252525; }
[data-testid="stAlert"] svg { color: #444; }
[data-testid="stDataFrame"] { border: 1px solid #e6e6e1; }
hr { border-color: #e5e5e1; }

@media (max-width: 640px) {
  .block-container { padding: 1rem .75rem 2rem .75rem; }
  [data-testid="stHorizontalBlock"] { flex-direction: column; }
  [data-testid="stHorizontalBlock"] > [data-testid="column"] { width: 100% !important; flex: 1 1 100% !important; }
  .fi-hero { padding: 1.25rem 1rem 1.1rem; }
  .fi-brand { line-height: 1.3; letter-spacing: .08em; }
  .fi-sub { margin-top: .45rem; letter-spacing: .1em; }
  .fi-notice { line-height: 1.6; }
  .fi-section { margin-top: 1.35rem; }
  [data-testid="stTabs"] button { padding: .45rem .5rem; font-size: .76rem; }
}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def header() -> None:
    st.markdown(
        '<div class="fi-hero">'
        '<p class="fi-brand">FASHION INSIGHT</p>'
        '<p class="fi-sub">PREMIUM RETAIL INTELLIGENCE · SOLID 26FW</p>'
        '<div class="fi-hero-rule"></div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="fi-notice"><b>DATA NOTE</b>상품코드·상품명은 솔리드옴므 26FW 상품 목록을 참고했으며, '
        '<u>판매량·재고·할인율·가격·원가는 모두 프로젝트용 가상 데이터</u>입니다. 실제 매장의 실적이 아닙니다.</div>',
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
