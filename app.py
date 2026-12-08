# ===== 고령 인구 비율이 높을수록 의료기관 수도 많을까? — Streamlit 대시보드 =====
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

# st.set_page_config는 맨 처음에 한 번만
st.set_page_config(page_title="고령 인구와 의료기관", layout="wide")

# ----- 함수 구역 (코랩 단계 3에서 만든 함수) -----

GROUP_ORDER = ["병원급", "요양병원", "의원", "치과", "한방"]
BAND_ORDER = ["20% 미만", "20~30%", "30% 이상"]
COLORS = {"병원급": "#257de0", "요양병원": "#f47230", "의원": "#00b894", "치과": "#f2a600", "한방": "#ee7fac"}


def to_sigungu(df):
    """종류별로 나뉜 행을 시군구 1행으로 합침 (인구는 시군구마다 한 번만 셈)"""
    if df.empty:
        return pd.DataFrame(columns=["시도명", "시군구명", "기관수", "총인구수", "65세이상인구",
                                     "고령인구비율", "고령구간", "인구1만명당_의료기관수"])
    sg = (df.groupby(["시도명", "시군구명"], as_index=False)
            .agg(기관수=("기관수", "sum"), 총인구수=("총인구수", "first"),
                 **{"65세이상인구": ("65세이상인구", "first")},
                 고령인구비율=("고령인구비율", "first"), 고령구간=("고령구간", "first")))
    sg["인구1만명당_의료기관수"] = (sg["기관수"] / sg["총인구수"] * 10000).round(2)
    return sg


def filter_data(df, sido_list, ratio_range, group_list):
    """사이드바에서 고른 시도 · 고령인구비율 범위 · 의료기관 종류에 맞는 행만 남김"""
    lo, hi = ratio_range
    cond = (df["시도명"].isin(sido_list)
            & df["고령인구비율"].between(lo, hi)
            & df["기관그룹"].isin(group_list))
    return df[cond].copy()


def kpi(df):
    """KPI 3개: (평균 고령인구비율 %, 인구 1만 명당 의료기관 수, 상관계수 r)"""
    sg = to_sigungu(df)
    if sg.empty:
        return 0.0, 0.0, 0.0                      # 빈 데이터면 0을 돌려줘 앱이 멈추지 않게 함
    pop = sg["총인구수"].sum()
    ratio = sg["65세이상인구"].sum() / pop * 100   # 지역마다 인구가 달라 합계로 나눔(가중 평균)
    per10k = sg["기관수"].sum() / pop * 10000
    if len(sg) < 3 or sg["고령인구비율"].nunique() < 2:
        r = 0.0                                   # 시군구가 너무 적으면 상관계수를 낼 수 없음
    else:
        r = sg["고령인구비율"].corr(sg["인구1만명당_의료기관수"])
    return round(float(ratio), 1), round(float(per10k), 1), round(float(r), 2)


def r_text(r):
    """상관계수를 쉬운 말로 바꿈 (AI 검토 제안 2 반영)"""
    a = abs(r)
    size = "거의 없음" if a < 0.1 else "약한" if a < 0.4 else "중간 정도의" if a < 0.7 else "강한"
    if size == "거의 없음":
        return "관계 거의 없음"
    return f"{size} {'음(-)의' if r < 0 else '양(+)의'} 관계"


def chart_group_bar(df):
    """근거1: 고령인구비율 구간별 인구 1만 명당 의료기관 수 평균 (막대)"""
    sg = to_sigungu(df)
    t = (sg.groupby("고령구간", as_index=False)
           .agg(평균=("인구1만명당_의료기관수", "mean"), 시군구수=("시군구명", "count")))
    t["평균"] = t["평균"].round(2)
    fig = px.bar(t, x="고령구간", y="평균", text="평균", hover_data=["시군구수"],
                 category_orders={"고령구간": BAND_ORDER}, color_discrete_sequence=["#257de0"],
                 labels={"고령구간": "고령인구비율 구간", "평균": "인구 1만 명당 의료기관 수(평균)"},
                 title="근거1. 고령인구비율 구간별 인구 1만 명당 의료기관 수")
    return fig


def chart_scatter(df):
    """근거2: 시군구별 고령인구비율 × 인구 1만 명당 의료기관 수 (산점도 + 추세선)"""
    sg = to_sigungu(df)
    sg["지역"] = sg["시도명"] + " " + sg["시군구명"]
    fig = px.scatter(sg, x="고령인구비율", y="인구1만명당_의료기관수", hover_name="지역",
                     color_discrete_sequence=["#257de0"],
                     labels={"고령인구비율": "고령인구비율(%)", "인구1만명당_의료기관수": "인구 1만 명당 의료기관 수"},
                     title="근거2. 고령인구비율과 인구 1만 명당 의료기관 수")
    if len(sg) >= 3 and sg["고령인구비율"].nunique() >= 2:
        a, b = np.polyfit(sg["고령인구비율"], sg["인구1만명당_의료기관수"], 1)   # 직선 추세선
        xs = np.linspace(sg["고령인구비율"].min(), sg["고령인구비율"].max(), 50)
        fig.add_trace(go.Scatter(x=xs, y=a * xs + b, mode="lines", name="추세선",
                                 line=dict(color="#ec4647", dash="dash", width=2)))
    return fig


def chart_type_stack(df):
    """근거3: 고령인구비율 구간별 의료기관 종류 구성 비율 (100% 누적 막대)"""
    t = df.groupby(["고령구간", "기관그룹"], as_index=False)["기관수"].sum()
    t["비율"] = (t["기관수"] / t.groupby("고령구간")["기관수"].transform("sum") * 100).round(1)
    fig = px.bar(t, x="고령구간", y="비율", color="기관그룹", text="비율",
                 category_orders={"고령구간": BAND_ORDER, "기관그룹": GROUP_ORDER},
                 color_discrete_map=COLORS, hover_data=["기관수"],
                 labels={"고령구간": "고령인구비율 구간", "비율": "구성 비율(%)", "기관그룹": "의료기관 종류"},
                 title="근거3. 고령인구비율 구간별 의료기관 종류 구성")
    fig.update_layout(barmode="stack")
    return fig


# ----- 데이터 읽기 (한 번 읽으면 저장해 두고 다시 씀) -----
@st.cache_data
def load_data():
    return pd.read_csv("merged.csv")


df = load_data()

# ----- 제목 = 우리 팀 질문 -----
st.title("고령 인구 비율이 높을수록 의료기관 수도 많을까?")
st.caption("자료: 건강보험심사평가원 요양기관 개설 현황(2025.12.31), 행정안전부 주민등록 인구통계(2026.11) · 의료기관 = 약국 · 보건기관 제외")

# ----- 사이드바 필터 -----
st.sidebar.header("필터")
sido_all = sorted(df["시도명"].unique())
sido_list = st.sidebar.multiselect("시도", sido_all, default=sido_all)
lo, hi = float(df["고령인구비율"].min()), float(df["고령인구비율"].max())
ratio_range = st.sidebar.slider("고령인구비율 범위(%)", min_value=lo, max_value=hi, value=(lo, hi), step=0.5)
group_list = st.sidebar.multiselect("의료기관 종류", GROUP_ORDER, default=GROUP_ORDER)

f = filter_data(df, sido_list, ratio_range, group_list)

# 필터 결과가 0행이면 안내 후 멈춤
if f.empty:
    st.warning("선택한 조건에 맞는 데이터가 없습니다. 필터를 다시 골라 주세요.")
    st.stop()

# ----- KPI 3개 -----
ratio, per10k, r = kpi(f)
c1, c2, c3 = st.columns(3)
c1.metric("평균 고령인구비율", f"{ratio}%")
c2.metric("인구 1만 명당 의료기관 수", f"{per10k}곳")
c3.metric("상관계수 r", f"{r}", r_text(r), delta_color="off")

# ----- 근거 차트 3개 -----
left, right = st.columns(2)
left.plotly_chart(chart_group_bar(f), use_container_width=True)
right.plotly_chart(chart_scatter(f), use_container_width=True)
st.plotly_chart(chart_type_stack(f), use_container_width=True)

# ----- 데이터 보기 (접기) -----
with st.expander("데이터 보기"):
    st.dataframe(to_sigungu(f).sort_values("고령인구비율", ascending=False), use_container_width=True)
