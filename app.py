import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import datetime as dt
import pandas as pd
from zoneinfo import ZoneInfo


st.set_page_config(page_title="股票走势图", layout="centered")

MARKET_SECTORS = {
    "🔥 科技七巨头 (Magnificent 7)": ["AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA"],
    "🤖 人工智能与芯片 (AI & Chips)": ["AMD", "INTC", "TSM", "ARM", "SMCI", "AVGO", "QCOM", "MU"],
    "💰 加密货币概念 (Crypto & Mining)": ["COIN", "MSTR", "MARA", "RIOT", "CLSK", "HOOD"],
    "🇨🇳 热门中概股 (China ADRs)": ["BABA", "PDD", "JD", "BIDU", "NIO", "XPEV", "LI"],
    "🏦 银行与金融 (Banking & Finance)": ["JPM", "BAC", "WFC", "C", "GS", "MS", "V", "MA"],
    "💊 医药与健康 (Healthcare)": ["LLY", "NVO", "PFE", "JNJ", "MRK", "ABBV"],
    "⚡ 新能源与电车 (EV & Green Energy)": ["RIVN", "LCID", "F", "GM", "ENPH", "FSLR"],
    "📉 全球核心指数 (Global Indices)": ["SPY", "QQQ", "DIA", "IWM", "TLT", "^VIX", "GLD", "SLV", "USO"],
}

default_tickers = list(MARKET_SECTORS["🔥 科技七巨头 (Magnificent 7)"])
default_date_range = (dt.date(2020, 1, 1), dt.date.today())

if "custom_sectors" not in st.session_state:
    st.session_state["custom_sectors"] = {}
if "new_sector_name" not in st.session_state:
    st.session_state["new_sector_name"] = ""
if "new_sector_tickers" not in st.session_state:
    st.session_state["new_sector_tickers"] = ""
if "edit_sector_tickers" not in st.session_state:
    st.session_state["edit_sector_tickers"] = ""
if "sector_selector" not in st.session_state:
    st.session_state["sector_selector"] = "🔥 科技七巨头 (Magnificent 7)"
if "selected_sector" not in st.session_state:
    st.session_state["selected_sector"] = str(st.session_state.get("sector_selector", "🔥 科技七巨头 (Magnificent 7)"))
if "tickers" not in st.session_state:
    st.session_state["tickers"] = list(default_tickers)
if "symbols" not in st.session_state:
    st.session_state["symbols"] = list(st.session_state.get("tickers", default_tickers))
if "short_window" not in st.session_state:
    st.session_state["short_window"] = 20
if "long_window" not in st.session_state:
    st.session_state["long_window"] = 50
if "take_profit_pct" not in st.session_state:
    st.session_state["take_profit_pct"] = 30
if "let_profits_run" not in st.session_state:
    st.session_state["let_profits_run"] = False
if "date_range" not in st.session_state:
    st.session_state["date_range"] = default_date_range
if "initial_capital" not in st.session_state:
    st.session_state["initial_capital"] = 10_000
if "selected_symbol" not in st.session_state:
    initial_symbols = list(st.session_state.get("symbols", []))
    st.session_state["selected_symbol"] = initial_symbols[0] if initial_symbols else default_tickers[0]
if "add_ticker" not in st.session_state:
    st.session_state["add_ticker"] = ""
if "enable_volume_filter" not in st.session_state:
    st.session_state["enable_volume_filter"] = False
if "enable_trailing_stop" not in st.session_state:
    st.session_state["enable_trailing_stop"] = False
if "trailing_stop_callback_pct" not in st.session_state:
    st.session_state["trailing_stop_callback_pct"] = 15
if "current_preset" not in st.session_state:
    st.session_state["current_preset"] = "balanced"


def set_sector_pool() -> None:
    sector_name = str(st.session_state.get("sector_selector", "🔥 科技七巨头 (Magnificent 7)"))
    st.session_state["selected_sector"] = sector_name
    custom_sectors = dict(st.session_state.get("custom_sectors", {}))
    all_sectors = {**MARKET_SECTORS, **custom_sectors}
    sector_tickers = list(all_sectors.get(sector_name, default_tickers))
    st.session_state["tickers"] = sector_tickers
    st.session_state["symbols"] = list(sector_tickers)
    current_selected = str(st.session_state.get("selected_symbol", ""))
    if (not current_selected) or (current_selected not in sector_tickers):
        st.session_state["selected_symbol"] = sector_tickers[0] if sector_tickers else default_tickers[0]
    if sector_name in custom_sectors:
        st.session_state["edit_sector_tickers"] = ", ".join(custom_sectors[sector_name])
    else:
        st.session_state["edit_sector_tickers"] = ""


def add_custom_sector() -> None:
    sector_name = str(st.session_state.get("new_sector_name", "")).strip()
    raw = str(st.session_state.get("new_sector_tickers", "")).strip()
    if (not sector_name) or (not raw):
        st.session_state["custom_sector_saved_msg"] = "板块名称和股票代码不能为空"
        return

    tickers_raw = [t.strip().upper() for t in raw.split(",")]
    tickers_clean: list[str] = []
    seen: set[str] = set()
    for t in tickers_raw:
        if not t:
            continue
        if t in seen:
            continue
        seen.add(t)
        tickers_clean.append(t)

    if not tickers_clean:
        st.session_state["custom_sector_saved_msg"] = "股票代码不能为空"
        return

    custom_sectors = dict(st.session_state.get("custom_sectors", {}))
    custom_sectors[sector_name] = tickers_clean
    st.session_state["custom_sectors"] = custom_sectors
    st.session_state["sector_selector"] = sector_name
    st.session_state["new_sector_name"] = ""
    st.session_state["new_sector_tickers"] = ""
    st.session_state["custom_sector_saved_msg"] = f"已保存板块：{sector_name}（{len(tickers_clean)} 支）"
    set_sector_pool()


def update_custom_sector() -> None:
    selected = str(st.session_state.get("sector_selector", "")).strip()
    raw = str(st.session_state.get("edit_sector_tickers", "")).strip()
    custom_sectors = dict(st.session_state.get("custom_sectors", {}))
    if (not selected) or (selected not in custom_sectors):
        return
    if not raw:
        st.session_state["custom_sector_saved_msg"] = "股票代码不能为空"
        return

    tickers_raw = [t.strip().upper() for t in raw.split(",")]
    tickers_clean: list[str] = []
    seen: set[str] = set()
    for t in tickers_raw:
        if not t:
            continue
        if t in seen:
            continue
        seen.add(t)
        tickers_clean.append(t)

    if not tickers_clean:
        st.session_state["custom_sector_saved_msg"] = "股票代码不能为空"
        return

    custom_sectors[selected] = tickers_clean
    st.session_state["custom_sectors"] = custom_sectors
    st.session_state["custom_sector_saved_msg"] = f"已更新板块：{selected}（{len(tickers_clean)} 支）"
    set_sector_pool()


def delete_custom_sector() -> None:
    selected = str(st.session_state.get("sector_selector", "")).strip()
    custom_sectors = dict(st.session_state.get("custom_sectors", {}))
    if selected in custom_sectors:
        del custom_sectors[selected]
        st.session_state["custom_sectors"] = custom_sectors
        st.session_state["custom_sector_saved_msg"] = f"已删除板块：{selected}"
    st.session_state["sector_selector"] = next(iter(MARKET_SECTORS.keys()))
    set_sector_pool()


def set_aggressive() -> None:
    st.session_state["current_preset"] = "aggressive"
    st.session_state["short_window"] = 5
    st.session_state["long_window"] = 20
    st.session_state["let_profits_run"] = True
    st.session_state["enable_trailing_stop"] = True
    st.session_state["trailing_stop_callback_pct"] = 25


def set_balanced() -> None:
    st.session_state["current_preset"] = "balanced"
    st.session_state["short_window"] = 20
    st.session_state["long_window"] = 60
    st.session_state["let_profits_run"] = False
    st.session_state["take_profit_pct"] = 100
    st.session_state["enable_trailing_stop"] = False


def set_defense() -> None:
    st.session_state["current_preset"] = "defense"
    st.session_state["short_window"] = 50
    st.session_state["long_window"] = 200
    st.session_state["let_profits_run"] = False
    st.session_state["take_profit_pct"] = 30
    st.session_state["enable_trailing_stop"] = False

st.markdown(
    """
<style>
html, body, [data-testid="stAppViewContainer"], [data-testid="stSidebar"] {
  font-family: Consolas, "Courier New", monospace !important;
}

[data-testid="stAppViewContainer"] {
  background: radial-gradient(circle at 20% 10%, rgba(0,255,255,0.08), transparent 40%),
              radial-gradient(circle at 80% 30%, rgba(255,0,153,0.06), transparent 45%),
              linear-gradient(180deg, #05060a 0%, #070913 55%, #05060a 100%) !important;
}

section[data-testid="stSidebar"] {
  background: rgba(0, 0, 0, 0.55) !important;
  border-right: 1px solid rgba(0, 255, 255, 0.22) !important;
}

div.stButton > button, div[data-testid="stButton"] > button {
  background: rgba(0, 0, 0, 0.35) !important;
  border: 2px solid #00ffff !important;
  color: #00ffff !important;
  border-radius: 0px !important;
  letter-spacing: 0.5px !important;
}

div.stButton > button:hover, div[data-testid="stButton"] > button:hover {
  box-shadow: 0 0 10px #00ffff !important;
  text-shadow: 0 0 6px rgba(0, 255, 255, 0.85) !important;
}

div.stButton > button:focus, div.stButton > button:focus-visible,
div[data-testid="stButton"] > button:focus, div[data-testid="stButton"] > button:focus-visible {
  box-shadow: 0 0 12px #00ffff !important;
  outline: none !important;
}

input, textarea, select, button {
  border-radius: 0px !important;
}

div[data-baseweb="select"] > div,
div[data-baseweb="input"] > div,
div[data-baseweb="textarea"] > div,
div[data-baseweb="datepicker"] > div,
div[data-baseweb="popover"] > div,
div[data-baseweb="menu"] > div {
  border-radius: 0px !important;
}

details[data-testid="stExpander"] > summary {
  border-radius: 0px !important;
}

div[data-testid="stDataFrame"],
div[data-testid="stMetric"],
div[data-testid="stExpander"] {
  background: rgba(0, 0, 0, 0.25) !important;
  border: 1px solid rgba(0, 255, 255, 0.12) !important;
}

div[data-testid="stProgress"] div[role="progressbar"] {
  background: rgba(57, 255, 20, 0.2) !important;
  border-radius: 0px !important;
}
div[data-testid="stProgress"] div[role="progressbar"] > div {
  background: #39ff14 !important;
}
</style>
""",
    unsafe_allow_html=True,
)

st.sidebar.markdown("📈 **Trader Master**")

with st.sidebar.expander("⚙️ 策略参数", expanded=True):
    st.checkbox(
        "🛡️ 启用成交量过滤 (Enable Volume Filter)",
        value=False,
        key="enable_volume_filter",
    )
    st.checkbox(
        "🎢 启用移动止损 (Trailing Stop)",
        value=False,
        key="enable_trailing_stop",
    )
    st.slider(
        "回撤阈值 (Callback %)",
        min_value=5,
        max_value=30,
        value=15,
        step=1,
        key="trailing_stop_callback_pct",
    )

enable_volume_filter = bool(st.session_state.get("enable_volume_filter", False))
enable_trailing_stop = bool(st.session_state.get("enable_trailing_stop", False))
trailing_stop_callback_pct = float(st.session_state.get("trailing_stop_callback_pct", 15))

now_et = dt.datetime.now(ZoneInfo("America/New_York"))
is_weekday = now_et.weekday() < 5
market_open_time = dt.time(9, 30)
market_close_time = dt.time(16, 0)
is_market_open = is_weekday and (market_open_time <= now_et.time() < market_close_time)
market_icon = "🟢" if is_market_open else "🔴"
market_status_text = "Market Open" if is_market_open else "Market Closed"
market_color = "#00CC00" if is_market_open else "#FF3333"

st.markdown(
    f"""
<div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: nowrap; margin-bottom: 20px;">
  <h1 style="margin: 0; white-space: nowrap; font-size: clamp(20px, 5vw, 40px);">🏛️ Trader Master</h1>
  <span style="font-size: 16px; padding: 5px 10px; border: 1px solid {market_color}; color: {market_color}; background-color: #000000; border-radius: 4px; white-space: nowrap;">
    {market_icon} {market_status_text}
  </span>
</div>
""",
    unsafe_allow_html=True,
)

with st.expander("📖 系统操作手册 (System Manual v1.0) | 点击展开"):
    st.markdown(
        """
## 🔰 系统作战档案 (System Protocol v1.2) 
**阅读顺序**：先看当前市场信号 (Tab 1) -> 进入模拟实验室验证 (Tab 2) -> 解读图表 -> 最后调整左侧参数控制策略。 
1️⃣ 第一步：每日信号 (Tab 1 - Daily Signal) 
这是你的‘早间简报’，用于快速扫描市场现状。 

📋 信号日报 (Daily Report) 
功能：自动扫描关注列表中的股票，给出当天的状态。 

建议解读： 

⚪ 持仓/观望：没有触发交易信号，按兵不动。 

🟢 买入信号：今日金叉 + RSI 健康。 

🔴 卖出信号：今日死叉或触发止损。 

🚀 猎杀机会 (Opportunity Hunter) 
功能：全市场扫描热点板块。 

📡 扫描频段： 

预设板块：一键切换‘科技七巨头’、‘加密货币’、‘全球指数’等。 

自定义板块：点击 ➕ 创建，输入代码 (如 COIN, MSTR)。选中后可编辑或删除。 

📊 AI 战术建议 (基于 RSI)： 

💎 极佳 (Oversold)：RSI < 45，超卖区，反弹概率大（捡钱机会）。 

✅ 稳健 (Solid)：RSI 45-60，趋势健康，适合上车。 

⚠️ 追高 (Heating Up)：RSI > 60，过热，随时可能回调，谨慎追单。 

2️⃣ 第二步：策略实验室 (Tab 2 - Strategy Lab) 
这是你的‘战术靶场’，用于验证策略在过去 3 年的表现。 

多股扫描：在红框区域输入代码（如 TSLA），按回车加入。系统会同时跑多只股票。 

日期筛选：拖动时间轴，测试特定时期（如 2022 熊市）的策略表现。 

胜负判定： 

📈 跑赢基准：红色字体的‘策略最终金额’高于‘买入持有’。证明你的策略比傻拿着强。 

🛡️ 最大回撤：数值越小越好（代表风险控制能力，抗跌）。 

3️⃣ 第三步：图表数据解读 (Visual Intelligence) 
如何看懂 K 线图上的那些标记？ 

🟢 Buy (绿色正三角)：金叉买入。即短期均线上穿长期均线，且满足 RSI/成交量条件。 

🔻 Sell (红色倒三角)：死叉卖出。即短期均线下穿长期均线。 

🛑 StopLoss (红色实心三角)：移动止损触发。股价从最高点回撤超过设定值，强制逃顶。 

📊 底部成交量柱： 

红/绿柱：当日涨跌颜色。 

蓝线：20日平均成交量线。 

意义：如果开启了‘成交量过滤’，只有绿柱高过蓝线时，才会买入。 

4️⃣ 第四步：左侧控制台 (Left Sidebar - Tuning) 
觉得策略不准？在这里调整引擎参数。 

🅰 战术预设 (一键模式) 
🚀 激进猎手：专攻 NVDA/TSLA。 极快均线 (5/20) + 移动止损 + 不设止盈。 

🛡️ 稳健趋势：专攻 AAPL/MSFT。 中速均线 (20/60) + 均线离场。 

🐻 熊市防御：大盘暴跌专用。 极慢均线 (50/200) + 过滤震荡。 

🅱 参数微调 (影响分析) 
均线 (MA Window)： 

调小 (如 5/10)：信号变多，反应快，但容易被震荡打脸。 

调大 (如 50/200)：信号变少，极其稳定，但会迟钝（吃不到鱼头）。 

🎢 移动止损 (Trailing Stop)： 

阈值越小 (如 10%)：利润锁得紧，但容易被洗盘震出局。 

阈值越大 (如 30%)：能抗住大波动，但利润回撤会变大。 

🛡️ 成交量过滤： 

开启：防假突破（妖股必备）。 

关闭：防止踏空缩量慢牛（蓝筹股建议关闭）。
"""
    )

st.markdown(
    """
<style>
div[data-baseweb="slider"] div[role="slider"] {
  width: 25px !important;
  height: 25px !important;
  background-color: #e74c3c !important;
}
div[data-baseweb="slider"] div[role="progressbar"] {
  height: 10px !important;
  background-color: rgba(231, 76, 60, 0.25) !important;
}
div[data-baseweb="slider"] div[role="progressbar"] > div {
  background-color: #e74c3c !important;
}
div[data-baseweb="slider"] > div {
  height: 10px !important;
}
div[role="tooltip"] {
  transform: translateY(-40px) !important;
}
div[role="tooltip"] > div {
  background: rgba(0, 0, 0, 0.6) !important;
  border: 0 !important;
  box-shadow: none !important;
  border-radius: 10px !important;
  padding: 6px 10px !important;
}
div[role="tooltip"] * {
  color: #ffffff !important;
  font-size: 24px !important;
  font-weight: 700 !important;
}
</style>
""",
    unsafe_allow_html=True,
)

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_price_data(symbol: str) -> pd.DataFrame | None:
    ticker = yf.Ticker(symbol)
    data = ticker.history(period="5y")
    if data.empty:
        return None
    if isinstance(data.index, pd.DatetimeIndex):
        try:
            data.index = data.index.tz_localize(None)
        except Exception:
            pass
    else:
        return None
    if "Close" not in data.columns:
        return None
    cols = ["Close"]
    if "Open" in data.columns:
        cols.append("Open")
    out = data[cols].copy()
    if "Open" not in out.columns:
        out["Open"] = out["Close"]
    if "Volume" in data.columns:
        out["Volume"] = pd.to_numeric(data["Volume"], errors="coerce")
    else:
        out["Volume"] = 0.0
    out["Volume"] = out["Volume"].fillna(0.0)
    return out


def add_indicators(df: pd.DataFrame, short_window: int, long_window: int) -> pd.DataFrame:
    out = df.copy()
    delta = out["Close"].diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    period = 14
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss
    out["RSI14"] = 100 - (100 / (1 + rs))
    short_label = f"MA{short_window}"
    long_label = f"MA{long_window}"
    out[short_label] = out["Close"].rolling(window=short_window).mean()
    out[long_label] = out["Close"].rolling(window=long_window).mean()
    if "Volume" not in out.columns:
        out["Volume"] = 0.0
    out["MA_Volume20"] = out["Volume"].rolling(window=20).mean()
    return out


def cross_masks(df: pd.DataFrame, short_label: str, long_label: str) -> tuple[pd.Series, pd.Series]:
    diff = df[short_label] - df[long_label]
    prev = diff.shift(1)
    golden = (prev <= 0) & (diff > 0)
    death = (prev >= 0) & (diff < 0)
    return golden.fillna(False), death.fillna(False)


def run_backtest(
    df: pd.DataFrame,
    buy_cross: pd.Series,
    sell_cross: pd.Series,
    take_profit_pct: float,
    enable_volume_filter: bool = False,
    let_profits_run: bool = False,
    enable_trailing_stop: bool = False,
    trailing_stop_callback_pct: float = 15.0,
    initial_cash: float = 10_000.0,
) -> dict:
    cash = float(initial_cash)
    shares = 0.0
    holding = False
    entry_price = None
    trade_profits: list[float] = []
    trade_signals: list[tuple[pd.Timestamp, float, str]] = []
    take_profit_count = 0
    equity: list[float] = []
    highest_price_since_entry = None

    for ts, close_price in df["Close"].items():
        current_price = float(close_price)
        if holding:
            if highest_price_since_entry is None:
                highest_price_since_entry = current_price
            elif current_price > float(highest_price_since_entry):
                highest_price_since_entry = current_price
        if enable_volume_filter:
            current_volume = df.at[ts, "Volume"] if "Volume" in df.columns else None
            current_ma_volume = df.at[ts, "MA_Volume20"] if "MA_Volume20" in df.columns else None
            volume_ok = (
                (current_volume is not None)
                and (current_ma_volume is not None)
                and (not pd.isna(current_volume))
                and (not pd.isna(current_ma_volume))
                and (float(current_volume) > float(current_ma_volume))
            )
        else:
            volume_ok = True
        if holding and (entry_price is not None) and (current_price <= entry_price * 0.92):
            cash = shares * current_price
            shares = 0.0
            holding = False
            trade_profits.append(current_price - entry_price)
            trade_signals.append((ts, current_price, "StopLoss"))
            entry_price = None
            highest_price_since_entry = None
        elif (
            holding
            and enable_trailing_stop
            and (highest_price_since_entry is not None)
            and (current_price < float(highest_price_since_entry) * (1 - trailing_stop_callback_pct / 100))
        ):
            cash = shares * current_price
            shares = 0.0
            holding = False
            if entry_price is not None:
                trade_profits.append(current_price - entry_price)
            trade_signals.append((ts, current_price, "Trailing Stop"))
            entry_price = None
            highest_price_since_entry = None
        elif (not let_profits_run) and holding and (entry_price is not None) and (
            current_price >= entry_price * (1 + take_profit_pct / 100)
        ):
            cash = shares * current_price
            shares = 0.0
            holding = False
            trade_profits.append(current_price - entry_price)
            trade_signals.append((ts, current_price, "TakeProfit"))
            take_profit_count += 1
            entry_price = None
            highest_price_since_entry = None
        elif bool(sell_cross.loc[ts]) and holding:
            cash = shares * current_price
            shares = 0.0
            holding = False
            if entry_price is not None:
                trade_profits.append(current_price - entry_price)
            trade_signals.append((ts, current_price, "Sell"))
            entry_price = None
            highest_price_since_entry = None
        elif bool(buy_cross.loc[ts]) and (not holding) and volume_ok:
            buy_price = current_price
            shares = cash / buy_price
            cash = 0.0
            holding = True
            entry_price = buy_price
            highest_price_since_entry = buy_price
            trade_signals.append((ts, buy_price, "Buy"))
        equity.append(cash + shares * current_price)

    equity_series = df["Close"].copy()
    equity_series[:] = equity
    final_value = float(equity_series.iloc[-1])

    first_close = float(df["Close"].iloc[0])
    buy_and_hold_shares = initial_cash / first_close
    buy_and_hold_equity = buy_and_hold_shares * df["Close"]
    buy_and_hold_final = float(buy_and_hold_equity.iloc[-1])

    strategy_drawdown = equity_series / equity_series.cummax() - 1
    benchmark_drawdown = buy_and_hold_equity / buy_and_hold_equity.cummax() - 1
    strategy_max_drawdown = float(strategy_drawdown.min() * 100)
    benchmark_max_drawdown = float(benchmark_drawdown.min() * 100)

    total_trades = len(trade_profits)
    if total_trades == 0:
        win_rate = None
        winning_trades = 0
    else:
        winning_trades = sum(1 for p in trade_profits if p > 0)
        win_rate = winning_trades / total_trades * 100

    return {
        "equity_series": equity_series,
        "final_value": final_value,
        "buy_and_hold_equity": buy_and_hold_equity,
        "buy_and_hold_final": buy_and_hold_final,
        "trade_profits": trade_profits,
        "trade_signals": trade_signals,
        "take_profit_count": take_profit_count,
        "strategy_max_drawdown": strategy_max_drawdown,
        "benchmark_max_drawdown": benchmark_max_drawdown,
        "win_rate": win_rate,
        "winning_trades": winning_trades,
        "total_trades": total_trades,
    }


def normalize_windows(short_window: int, long_window: int) -> tuple[int, int]:
    sw = int(short_window)
    lw = int(long_window)
    sw = max(5, min(50, sw))
    lw = max(20, min(200, lw))
    if sw >= lw:
        lw = min(200, max(20, sw + 1))
        sw = min(sw, lw - 1)
    return sw, lw


def normalize_date_range(date_range) -> tuple[dt.date, dt.date]:
    default_start = dt.date(2020, 1, 1)
    default_end = dt.date.today()
    if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
        start_date, end_date = date_range
        if isinstance(start_date, dt.date) and isinstance(end_date, dt.date) and (start_date <= end_date):
            return start_date, end_date
    return default_start, default_end


def build_scan_df(
    symbols: list[str],
    short_window: int,
    long_window: int,
    take_profit_pct: float,
    initial_cash: float,
    enable_volume_filter: bool,
    let_profits_run: bool,
    enable_trailing_stop: bool,
    trailing_stop_callback_pct: float,
    start_dt: dt.datetime,
    end_dt: dt.datetime,
) -> pd.DataFrame:
    scan_rows: list[dict] = []
    for s in symbols:
        df_raw = fetch_price_data(s)
        if (df_raw is None) or df_raw.empty:
            scan_rows.append(
                {"股票代码": s, "当前价格": "N/A", "趋势": "N/A", "操作建议": "⚪ 持仓/观望 (Hold)", "更新时间": "N/A"}
            )
            continue

        df = add_indicators(df_raw, short_window, long_window)
        short_label = f"MA{short_window}"
        long_label = f"MA{long_window}"
        last_ts = df.index.max()
        last_close = float(df["Close"].iloc[-1])
        last_rsi = df["RSI14"].iloc[-1]

        if pd.isna(df[short_label].iloc[-1]) or pd.isna(df[long_label].iloc[-1]):
            trend = "N/A"
        elif df[short_label].iloc[-1] > df[long_label].iloc[-1]:
            trend = "上涨"
        elif df[short_label].iloc[-1] < df[long_label].iloc[-1]:
            trend = "下跌"
        else:
            trend = "持平"

        golden, death = cross_masks(df, short_label, long_label)
        scan_backtest = df.loc[(df.index >= start_dt) & (df.index <= end_dt)].copy()
        if scan_backtest.empty:
            advice = "⚪ 持仓/观望 (Hold)"
            update_ts = last_ts
        else:
            golden_bt = golden.loc[scan_backtest.index]
            death_bt = death.loc[scan_backtest.index]
            last_rsi_bt = scan_backtest["RSI14"].iloc[-1]
            if enable_volume_filter:
                last_volume = scan_backtest["Volume"].iloc[-1] if "Volume" in scan_backtest.columns else None
                last_volume_ma = scan_backtest["MA_Volume20"].iloc[-1] if "MA_Volume20" in scan_backtest.columns else None
                vol_ok_today = (
                    (last_volume is not None)
                    and (last_volume_ma is not None)
                    and (not pd.isna(last_volume))
                    and (not pd.isna(last_volume_ma))
                    and (float(last_volume) > float(last_volume_ma))
                )
            else:
                vol_ok_today = True
            buy_today = (
                bool(golden_bt.iloc[-1]) and (not pd.isna(last_rsi_bt)) and (float(last_rsi_bt) < 70) and vol_ok_today
            )
            sell_today = bool(death_bt.iloc[-1])

            if enable_volume_filter and ("Volume" in scan_backtest.columns and "MA_Volume20" in scan_backtest.columns):
                vol_ok_bt = (scan_backtest["Volume"] > scan_backtest["MA_Volume20"]).fillna(False)
            else:
                vol_ok_bt = pd.Series(True, index=scan_backtest.index)
            buy_bt = (golden_bt & (scan_backtest["RSI14"] < 70).fillna(False) & vol_ok_bt).fillna(False)
            bt_result = run_backtest(
                scan_backtest[["Close", "Volume", "MA_Volume20"]],
                buy_cross=buy_bt,
                sell_cross=death_bt.fillna(False),
                take_profit_pct=take_profit_pct,
                enable_volume_filter=enable_volume_filter,
                let_profits_run=let_profits_run,
                enable_trailing_stop=enable_trailing_stop,
                trailing_stop_callback_pct=trailing_stop_callback_pct,
                initial_cash=initial_cash,
            )
            last_bt_ts = scan_backtest.index[-1]
            action_today = None
            for ts2, _price2, sig in reversed(bt_result["trade_signals"]):
                if ts2 == last_bt_ts:
                    action_today = sig
                    break
                if ts2 < last_bt_ts:
                    break

            if (action_today in ("Sell", "StopLoss", "TakeProfit", "Trailing Stop")) or sell_today:
                advice = "🔴 卖出 (Sell)"
            elif buy_today:
                advice = "🟢 买入 (Buy)"
            else:
                advice = "⚪ 持仓/观望 (Hold)"
            update_ts = last_bt_ts

        scan_rows.append(
            {
                "股票代码": s,
                "操作建议": advice,
                "趋势": trend,
                "当前价格": f"{last_close:,.2f}",
                "更新时间": update_ts.strftime("%Y-%m-%d") if isinstance(update_ts, pd.Timestamp) else str(update_ts),
            }
        )

    return pd.DataFrame(scan_rows)[["股票代码", "当前价格", "趋势", "操作建议", "更新时间"]]

tickers = list(st.session_state.get("tickers", default_tickers))


def add_ticker_from_input() -> None:
    raw = str(st.session_state.get("add_ticker", "")).strip()
    if not raw:
        return
    symbol = raw.upper()
    tickers_list = list(st.session_state.get("tickers", default_tickers))
    if symbol not in tickers_list:
        tickers_list.append(symbol)
        st.session_state["tickers"] = tickers_list
    selected = list(st.session_state.get("symbols", []))
    if symbol not in selected:
        selected.append(symbol)
        st.session_state["symbols"] = selected
    st.session_state["selected_symbol"] = symbol
    st.session_state["add_ticker"] = ""

tab_signal, tab_lab = st.tabs(["📊 每日信号 (Daily Signal)", "🧪 策略实验室 (Strategy Lab)"])

symbols = list(st.session_state.get("symbols", tickers))
short_window, long_window = normalize_windows(
    st.session_state.get("short_window", 20),
    st.session_state.get("long_window", 50),
)
take_profit_pct = float(st.session_state.get("take_profit_pct", 30))
let_profits_run = bool(st.session_state.get("let_profits_run", False))
initial_capital = float(st.session_state.get("initial_capital", 10_000))
start_date, end_date = normalize_date_range(st.session_state.get("date_range", default_date_range))
start_dt = dt.datetime.combine(start_date, dt.time.min)
end_dt = dt.datetime.combine(end_date, dt.time.max)

if not symbols:
    symbols = list(tickers)

scan_df = build_scan_df(
    symbols,
    short_window,
    long_window,
    take_profit_pct,
    initial_capital,
    enable_volume_filter,
    let_profits_run,
    enable_trailing_stop,
    trailing_stop_callback_pct,
    start_dt,
    end_dt,
)

with tab_signal:
    st.header("信号日报")
    st.dataframe(scan_df, use_container_width=True, hide_index=True)

    st.subheader("🚀 猎杀机会 (Opportunity Hunter)")

    sector_pool = {**MARKET_SECTORS, **dict(st.session_state.get("custom_sectors", {}))}
    if str(st.session_state.get("sector_selector", "")) not in sector_pool:
        st.session_state["sector_selector"] = next(iter(sector_pool.keys()))

    st.selectbox(
        "📡 选择扫描频段 (Select Sector)",
        options=list(sector_pool.keys()),
        key="sector_selector",
        on_change=set_sector_pool,
    )

    selected_sector = str(st.session_state.get("sector_selector", ""))
    custom_sectors = dict(st.session_state.get("custom_sectors", {}))
    if selected_sector in custom_sectors:
        current_tickers = list(custom_sectors.get(selected_sector, []))
        sector_type = "👤 自定义板块"
    else:
        current_tickers = list(MARKET_SECTORS.get(selected_sector, []))
        sector_type = "📦 预设板块"
    if current_tickers:
        st.caption(f"{sector_type} | 包含 {len(current_tickers)} 只标的：")
        st.markdown(" ".join([f"`{t}`" for t in current_tickers]))
    else:
        st.warning("⚠️ 该板块为空")

    if selected_sector in custom_sectors:
        with st.expander(f"⚙️ 管理板块: {selected_sector}", expanded=True):
            col_edit, col_del = st.columns([3, 1])
            with col_edit:
                st.text_input(
                    "编辑成分股 (Edit Tickers)",
                    value=", ".join(custom_sectors[selected_sector]),
                    key="edit_sector_tickers",
                )
                st.button("💾 保存修改 (Update)", on_click=update_custom_sector)
            with col_del:
                st.write("")
                st.write("")
                st.button("🗑️ 删除板块 (Delete)", type="primary", on_click=delete_custom_sector)

    custom_sector_msg = str(st.session_state.get("custom_sector_saved_msg", "")).strip()
    if custom_sector_msg:
        if custom_sector_msg.startswith(("已保存板块", "已更新板块", "已删除板块")):
            st.success(custom_sector_msg)
        else:
            st.error(custom_sector_msg)
        st.session_state["custom_sector_saved_msg"] = ""

    with st.expander("➕ 创建自定义板块 (Create Custom Sector)"):
        st.text_input("板块名称", key="new_sector_name")
        st.text_input("股票代码（逗号分隔）", key="new_sector_tickers")
        st.button("💾 保存板块", on_click=add_custom_sector)

    hot_tickers = list(st.session_state.get("tickers", default_tickers))

    if st.button("🔍 扫描热门股机会"):
        progress = st.progress(0)
        status = st.empty()
        recommended: list[dict] = []
        total = len(hot_tickers)

        for i, symbol in enumerate(hot_tickers, start=1):
            progress.progress(int(i / total * 100))
            status.write(f"正在扫描: {symbol} ({i}/{total})")

            df_raw = fetch_price_data(symbol)
            if (df_raw is None) or df_raw.empty:
                continue

            df_ind = add_indicators(df_raw, 20, 50)
            ma20_label = "MA20"
            ma50_label = "MA50"
            df_valid = df_ind.dropna(subset=[ma20_label, ma50_label, "RSI14", "Volume", "MA_Volume20"])
            if df_valid.empty:
                continue

            last = df_valid.iloc[-1]
            close_price = float(last["Close"])
            ma20 = float(last[ma20_label])
            ma50 = float(last[ma50_label])
            rsi = float(last["RSI14"])
            volume = float(last["Volume"])
            volume_ma = float(last["MA_Volume20"])

            if (ma20 > ma50) and (rsi < 70) and (close_price > ma20) and ((not enable_volume_filter) or (volume > volume_ma)):
                rsi_display = int(round(rsi))
                if rsi < 45:
                    ai_advice = "💎 极佳 (Oversold)"
                elif rsi <= 60:
                    ai_advice = "✅ 稳健 (Solid)"
                else:
                    ai_advice = "⚠️ 追高 (Heating Up)"
                recommended.append(
                    {"股票代码": symbol, "当前价格": close_price, "RSI": rsi_display, "AI 建议": ai_advice}
                )

        status.empty()
        progress.empty()

        if recommended:
            st.balloons()
            recommended_df = pd.DataFrame(recommended)
            recommended_df_view = recommended_df.set_index("股票代码")
            st.dataframe(
                recommended_df_view,
                column_config={
                    "RSI": st.column_config.ProgressColumn(
                        "RSI 热度",
                        help="RSI指标，越低越安全",
                        format="%d",
                        min_value=0,
                        max_value=100,
                    ),
                    "当前价格": st.column_config.NumberColumn("现价 (USD)", format="$%.2f"),
                    "AI 建议": st.column_config.TextColumn("AI 战术建议"),
                },
                use_container_width=True,
            )
            st.download_button(
                "📥 导出扫描结果 (CSV)",
                data=recommended_df.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"opportunity_hunter_{dt.date.today().isoformat()}.csv",
                mime="text/csv",
            )
        else:
            st.info("当前没有符合策略的完美机会")

with tab_lab:
    st.header("策略实验室")

    with st.expander("⚙️ 策略参数与资金设置 (点击展开/收起)", expanded=True):
        current_preset = str(st.session_state.get("current_preset", "balanced"))
        preset_a, preset_b, preset_c = st.columns(3)
        with preset_a:
            st.button(
                "✅ 激进猎手 (已激活)" if current_preset == "aggressive" else "🚀 激进猎手",
                on_click=set_aggressive,
            )
        with preset_b:
            st.button(
                "✅ 稳健趋势 (已激活)" if current_preset == "balanced" else "🛡️ 稳健趋势",
                on_click=set_balanced,
            )
        with preset_c:
            st.button(
                "✅ 熊市防御 (已激活)" if current_preset == "defense" else "🐻 熊市防御",
                on_click=set_defense,
            )

        current_short = int(st.session_state.get("short_window", 20))
        current_long = int(st.session_state.get("long_window", 50))
        current_tp = int(st.session_state.get("take_profit_pct", 30))

        top_left, top_right = st.columns(2)
        with top_left:
            st.multiselect("多股扫描", options=list(st.session_state.get("tickers", default_tickers)), key="symbols")
            st.text_input(
                "➕ 添加新股票 (输入代码如 SPY)",
                key="add_ticker",
                on_change=add_ticker_from_input,
            )
        with top_right:
            st.number_input(
                "初始本金 (USD)",
                min_value=0,
                step=1_000,
                key="initial_capital",
            )
            st.date_input(
                "日期筛选",
                min_value=dt.date(2020, 1, 1),
                max_value=dt.date.today(),
                key="date_range",
            )

        mid_left, mid_right = st.columns(2)
        with mid_left:
            st.slider(
                f"短期均线: {current_short} 日", min_value=5, max_value=50, format="%d", key="short_window"
            )
            st.slider(
                f"长期均线: {current_long} 日",
                min_value=20,
                max_value=200,
                format="%d",
                key="long_window",
            )
        with mid_right:
            st.checkbox("♾️ 不设止盈 (Let Profits Run)", value=False, key="let_profits_run")
            st.slider(
                f"止盈百分比: {current_tp}%",
                min_value=10,
                max_value=1000,
                format="%d%%",
                key="take_profit_pct",
            )

        symbols_for_select = st.session_state.get("symbols", tickers)
        if not symbols_for_select:
            symbols_for_select = list(tickers)
        st.selectbox("选择查看详细回测的股票", options=symbols_for_select, key="selected_symbol")

    raw_symbols = st.session_state.get("symbols", tickers)
    if not raw_symbols:
        st.info("请至少选择一只股票")
        st.stop()

    raw_short = st.session_state.get("short_window", 20)
    raw_long = st.session_state.get("long_window", 50)
    short_window, long_window = normalize_windows(raw_short, raw_long)
    if int(raw_short) >= int(raw_long):
        st.error("短期均线必须小于长期均线，请调整滑块。")
        st.stop()

    date_range = st.session_state.get("date_range", default_date_range)
    if (not isinstance(date_range, (tuple, list))) or (len(date_range) != 2):
        st.info("请选择结束日期")
        st.stop()
    start_date, end_date = date_range
    if start_date > end_date:
        st.error("开始日期不能晚于结束日期，请重新选择。")
        st.stop()
    start_dt = dt.datetime.combine(start_date, dt.time.min)
    end_dt = dt.datetime.combine(end_date, dt.time.max)

    take_profit_pct = float(st.session_state.get("take_profit_pct", 30))
    let_profits_run = bool(st.session_state.get("let_profits_run", False))
    initial_capital = float(st.session_state.get("initial_capital", 10_000))
    symbols = list(raw_symbols)
    scan_df = build_scan_df(
        symbols,
        short_window,
        long_window,
        take_profit_pct,
        initial_capital,
        enable_volume_filter,
        let_profits_run,
        enable_trailing_stop,
        trailing_stop_callback_pct,
        start_dt,
        end_dt,
    )

    selected_symbol = str(st.session_state.get("selected_symbol", symbols[0]))
    if selected_symbol not in symbols:
        selected_symbol = symbols[0]
        st.session_state["selected_symbol"] = selected_symbol

    data = fetch_price_data(selected_symbol)
    if (data is None) or data.empty:
        st.error("没有获取到数据，请稍后重试。")
        st.stop()

    price_data = add_indicators(data, short_window, long_window)
    short_label = f"MA{short_window}"
    long_label = f"MA{long_window}"

    backtest_mask = (price_data.index >= start_dt) & (price_data.index <= end_dt)
    backtest_data = price_data.loc[backtest_mask, ["Close", "Open", "Volume", "MA_Volume20"]].copy()
    if backtest_data.empty:
        st.error("该日期范围内没有数据，请调整日期筛选。")
        st.stop()

    golden, death = cross_masks(price_data, short_label, long_label)
    golden_bt = golden.loc[backtest_data.index]
    death_bt = death.loc[backtest_data.index]
    if enable_volume_filter and ("Volume" in price_data.columns and "MA_Volume20" in price_data.columns):
        vol_ok_bt = (price_data.loc[backtest_data.index, "Volume"] > price_data.loc[backtest_data.index, "MA_Volume20"]).fillna(False)
    else:
        vol_ok_bt = pd.Series(True, index=backtest_data.index)
    buy_bt = (golden_bt & (price_data.loc[backtest_data.index, "RSI14"] < 70).fillna(False) & vol_ok_bt).fillna(False)

    ma_view = price_data.dropna(subset=[short_label, long_label])
    if ma_view.empty:
        st.info("数据不足，无法计算均线趋势")
    else:
        latest_row = ma_view.iloc[-1]
        if latest_row[short_label] > latest_row[long_label]:
            st.success(f"上涨趋势：今日 {short_label} 大于 {long_label}")
        elif latest_row[short_label] < latest_row[long_label]:
            st.warning(f"下跌趋势：今日 {short_label} 小于 {long_label}")
        else:
            st.info(f"趋势不明：今日 {short_label} 等于 {long_label}")

    result = run_backtest(
        backtest_data,
        buy_cross=buy_bt,
        sell_cross=death_bt.fillna(False),
        take_profit_pct=take_profit_pct,
        enable_volume_filter=enable_volume_filter,
        let_profits_run=let_profits_run,
        enable_trailing_stop=enable_trailing_stop,
        trailing_stop_callback_pct=trailing_stop_callback_pct,
        initial_cash=initial_capital,
    )

    final_value = result["final_value"]
    buy_and_hold_final = result["buy_and_hold_final"]
    diff = final_value - buy_and_hold_final

    st.subheader("回测结果")
    st.write(f"策略最终金额：${final_value:,.2f}")
    st.write(f"买入持有金额：${buy_and_hold_final:,.2f}")

    if diff > 0:
        st.markdown(
            f"<div style='color:#00AA00; font-size:24px; font-weight:700;'>🎉 跑赢基准！超额收益: +${diff:,.2f}</div>",
            unsafe_allow_html=True,
        )
    elif diff < 0:
        st.markdown(
            f"<div style='color:#FF0000; font-size:24px; font-weight:700;'>📉 跑输基准！落后: -${abs(diff):,.2f}</div>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown("<div style='font-size:22px; font-weight:700;'>持平：策略与基准相同</div>", unsafe_allow_html=True)

    st.markdown(
        f"<div style='color:#FF0000; font-size:18px; font-weight:700;'>最大回撤(策略): {result['strategy_max_drawdown']:.1f}%</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        f"<div style='color:#FF0000; font-size:18px; font-weight:700;'>最大回撤(基准): {result['benchmark_max_drawdown']:.1f}%</div>",
        unsafe_allow_html=True,
    )

    if result["win_rate"] is None:
        st.write("交易胜率: 暂无交易")
    else:
        st.write(f"交易胜率: {result['win_rate']:.1f}% ({result['winning_trades']}/{result['total_trades']})")
    st.write(f"止盈触发次数: {result['take_profit_count']}")

    st.subheader(f"{selected_symbol} 详细回测图")

    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        row_heights=[0.6, 0.2, 0.2],
        specs=[[{"secondary_y": True}], [{"secondary_y": False}], [{"secondary_y": False}]],
    )

    fig.add_trace(
        go.Scatter(
            x=backtest_data.index,
            y=backtest_data["Close"],
            mode="lines",
            name="收盘价",
            line=dict(color="#1f77b4"),
            hovertemplate="日期=%{x|%Y-%m-%d}<br>价格=%{y:.2f}<extra>收盘价</extra>",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=backtest_data.index,
            y=price_data.loc[backtest_data.index, short_label],
            mode="lines",
            name=short_label,
            line=dict(color="#FFD700"),
            hovertemplate=f"日期=%{{x|%Y-%m-%d}}<br>价格=%{{y:.2f}}<extra>{short_label}</extra>",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=backtest_data.index,
            y=price_data.loc[backtest_data.index, long_label],
            mode="lines",
            name=long_label,
            line=dict(color="#FF0000"),
            hovertemplate=f"日期=%{{x|%Y-%m-%d}}<br>价格=%{{y:.2f}}<extra>{long_label}</extra>",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=backtest_data.index,
            y=result["buy_and_hold_equity"],
            mode="lines",
            name="买入持有(资金)",
            line=dict(color="#888888", dash="dash"),
            hovertemplate="日期=%{x|%Y-%m-%d}<br>金额=%{y:,.2f}<extra>买入持有</extra>",
        ),
        row=1,
        col=1,
        secondary_y=True,
    )

    trade_signals = result["trade_signals"]
    if enable_volume_filter and trade_signals and ("Volume" in backtest_data.columns) and ("MA_Volume20" in backtest_data.columns):
        strict_signals: list[tuple[pd.Timestamp, float, str]] = []
        for ts, price, sig in trade_signals:
            if sig == "Buy":
                if float(backtest_data.at[ts, "Volume"]) <= float(backtest_data.at[ts, "MA_Volume20"]):
                    continue
            strict_signals.append((ts, price, sig))
        trade_signals = strict_signals
    if trade_signals:
        buy_x = [t[0] for t in trade_signals if t[2] == "Buy"]
        buy_y = [t[1] for t in trade_signals if t[2] == "Buy"]
        sell_x = [t[0] for t in trade_signals if t[2] == "Sell"]
        sell_y = [t[1] for t in trade_signals if t[2] == "Sell"]
        stop_x = [t[0] for t in trade_signals if t[2] == "StopLoss"]
        stop_y = [t[1] for t in trade_signals if t[2] == "StopLoss"]
        trail_x = [t[0] for t in trade_signals if t[2] == "Trailing Stop"]
        trail_y = [t[1] for t in trade_signals if t[2] == "Trailing Stop"]
        tp_x = [t[0] for t in trade_signals if t[2] == "TakeProfit"]
        tp_y = [t[1] for t in trade_signals if t[2] == "TakeProfit"]

        if buy_x:
            fig.add_trace(
                go.Scatter(
                    x=buy_x,
                    y=buy_y,
                    mode="markers",
                    name="Buy",
                    marker=dict(symbol="triangle-up", size=18, color="#00AA00"),
                    hovertemplate="Buy<br>日期=%{x|%Y-%m-%d}<br>价格=%{y:.2f}<extra></extra>",
                ),
                row=1,
                col=1,
            )
        if sell_x:
            fig.add_trace(
                go.Scatter(
                    x=sell_x,
                    y=sell_y,
                    mode="markers",
                    name="Sell",
                    marker=dict(symbol="triangle-down", size=18, color="#FF0000"),
                    hovertemplate="Sell<br>日期=%{x|%Y-%m-%d}<br>价格=%{y:.2f}<extra></extra>",
                ),
                row=1,
                col=1,
            )
        if stop_x:
            fig.add_trace(
                go.Scatter(
                    x=stop_x,
                    y=stop_y,
                    mode="markers",
                    name="StopLoss",
                    marker=dict(symbol="triangle-down", size=18, color="#FF0000"),
                    hovertemplate="StopLoss<br>日期=%{x|%Y-%m-%d}<br>价格=%{y:.2f}<extra></extra>",
                ),
                row=1,
                col=1,
            )
        if trail_x:
            fig.add_trace(
                go.Scatter(
                    x=trail_x,
                    y=trail_y,
                    mode="markers",
                    name="Trailing Stop",
                    marker=dict(symbol="triangle-down", size=18, color="#FFA500"),
                    hovertemplate="Trailing Stop<br>日期=%{x|%Y-%m-%d}<br>价格=%{y:.2f}<extra></extra>",
                ),
                row=1,
                col=1,
            )
        if tp_x:
            fig.add_trace(
                go.Scatter(
                    x=tp_x,
                    y=tp_y,
                    mode="markers",
                    name="TakeProfit",
                    marker=dict(symbol="star", size=18, color="#800080"),
                    hovertemplate="TakeProfit<br>日期=%{x|%Y-%m-%d}<br>价格=%{y:.2f}<extra></extra>",
                ),
                row=1,
                col=1,
            )

    rsi_view = price_data.loc[backtest_data.index, "RSI14"]
    x_vals = backtest_data.index
    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=[70] * len(x_vals),
            mode="lines",
            line=dict(color="rgba(0,0,0,0)"),
            showlegend=False,
            hoverinfo="skip",
        ),
        row=2,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=rsi_view.where(rsi_view > 70, 70),
            mode="lines",
            line=dict(color="rgba(255,0,0,0)"),
            fill="tonexty",
            fillcolor="rgba(255,0,0,0.25)",
            showlegend=False,
            hoverinfo="skip",
        ),
        row=2,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=[30] * len(x_vals),
            mode="lines",
            line=dict(color="rgba(0,0,0,0)"),
            showlegend=False,
            hoverinfo="skip",
        ),
        row=2,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=rsi_view.where(rsi_view < 30, 30),
            mode="lines",
            line=dict(color="rgba(0,128,0,0)"),
            fill="tonexty",
            fillcolor="rgba(0,128,0,0.25)",
            showlegend=False,
            hoverinfo="skip",
        ),
        row=2,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=rsi_view,
            mode="lines",
            name="RSI14",
            line=dict(color="#6A5ACD"),
            hovertemplate="日期=%{x|%Y-%m-%d}<br>RSI=%{y:.1f}<extra>RSI14</extra>",
        ),
        row=2,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=[70] * len(x_vals),
            mode="lines",
            line=dict(color="rgba(255,0,0,0.6)", dash="dash"),
            showlegend=False,
            hoverinfo="skip",
        ),
        row=2,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=[30] * len(x_vals),
            mode="lines",
            line=dict(color="rgba(0,128,0,0.6)", dash="dash"),
            showlegend=False,
            hoverinfo="skip",
        ),
        row=2,
        col=1,
    )

    volume_view = backtest_data["Volume"] if "Volume" in backtest_data.columns else None
    volume_ma_view = backtest_data["MA_Volume20"] if "MA_Volume20" in backtest_data.columns else None
    if (volume_view is not None) and (volume_ma_view is not None):
        open_view = backtest_data["Open"] if "Open" in backtest_data.columns else backtest_data["Close"]
        close_view = backtest_data["Close"]
        bar_colors = ["#00CC00" if float(c) >= float(o) else "#FF3333" for o, c in zip(open_view, close_view)]
        fig.add_trace(
            go.Bar(
                x=x_vals,
                y=volume_view,
                name="成交量",
                marker_color=bar_colors,
                opacity=0.45,
                hovertemplate="日期=%{x|%Y-%m-%d}<br>成交量=%{y:,.0f}<extra>成交量</extra>",
            ),
            row=3,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=volume_ma_view,
                mode="lines",
                name="MA_Volume20",
                line=dict(color="#00FFFF", width=2),
                hovertemplate="日期=%{x|%Y-%m-%d}<br>均量=%{y:,.0f}<extra>MA_Volume20</extra>",
            ),
            row=3,
            col=1,
        )

    fig.update_layout(
        margin=dict(l=10, r=10, t=10, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hovermode="x unified",
        dragmode="zoom",
    )
    fig.update_xaxes(title_text="日期", row=3, col=1)
    fig.update_yaxes(title_text="价格", row=1, col=1, secondary_y=False)
    fig.update_yaxes(title_text="资金(美元)", row=1, col=1, secondary_y=True, showgrid=False)
    fig.update_yaxes(title_text="RSI(14)", row=2, col=1, range=[0, 100])
    fig.update_yaxes(title_text="成交量", row=3, col=1)
    if (volume_view is not None) and (volume_ma_view is not None) and (len(volume_view) > 0):
        volume_cap = float(max(volume_view.quantile(0.99), volume_ma_view.max()) * 1.1)
        if volume_cap > 0:
            fig.update_yaxes(range=[0, volume_cap], row=3, col=1)
    st.plotly_chart(fig, use_container_width=True, config={"scrollZoom": True, "displayModeBar": True})

st.sidebar.markdown("---")
st.sidebar.caption("🛠️ Developed by: Master Trader")
st.sidebar.caption("© 2026 All Rights Reserved")
st.sidebar.caption("Version 1.0.0 (Pro)")

