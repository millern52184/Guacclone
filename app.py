import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime

st.set_page_config(page_title="GuacClone - Options & Confluence Scanner", layout="wide")

# -----------------------------------------------------------------------------
# Technical Indicator Helpers
# -----------------------------------------------------------------------------
def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))

def ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()

def score_candle(row: pd.Series) -> tuple[str, int, str]:
    """
    Scores the latest closed candle using body vs. wick geometry.
    Returns (Bias Label, Score -100 to 100, Detail string)
    """
    o, h, l, c = float(row["Open"]), float(row["High"]), float(row["Low"]), float(row["Close"])
    rng = h - l
    if rng <= 0:
        return "NEUTRAL", 0, "Flat candle"

    body = abs(c - o)
    body_pct = body / rng
    upper_wick = h - max(o, c)
    lower_wick = min(o, c) - l
    upper_pct = upper_wick / rng
    lower_pct = lower_wick / rng

    # Strong momentum (large body, minimal wicks)
    if body_pct >= 0.70:
        if c > o:
            return "BULLISH MOMENTUM", int(body_pct * 100), f"Body {body_pct*100:.0f}% (Green)"
        else:
            return "BEARISH MOMENTUM", -int(body_pct * 100), f"Body {body_pct*100:.0f}% (Red)"

    # Reversal / rejection (small body, long wick)
    if lower_pct >= 0.55 and lower_pct > upper_pct:
        return "BULLISH REJECTION", int(lower_pct * 100), f"Lower wick {lower_pct*100:.0f}%"
    if upper_pct >= 0.55 and upper_pct > lower_pct:
        return "BEARISH REJECTION", -int(upper_pct * 100), f"Upper wick {upper_pct*100:.0f}%"

    return "NEUTRAL", 0, f"Body {body_pct*100:.0f}% | U-wick {upper_pct*100:.0f}% | L-wick {lower_pct*100:.0f}%"

def get_mtf_dataframe(ticker_symbol: str, tf: str) -> pd.DataFrame:
    """Fetches and resamples OHLCV data for 4H, 1D, or 1W."""
    if tf == "4H":
        df = yf.download(ticker_symbol, period="60d", interval="1h", progress=False, auto_adjust=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        if df.empty:
            return df
        df = df.resample("4h").agg({
            "Open": "first",
            "High": "max",
            "Low": "min",
            "Close": "last",
            "Volume": "sum"
        }).dropna()
    elif tf == "1D":
        df = yf.download(ticker_symbol, period="1y", interval="1d", progress=False, auto_adjust=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
    else:  # 1W
        df = yf.download(ticker_symbol, period="3y", interval="1wk", progress=False, auto_adjust=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
    return df.dropna()

def analyze_timeframe(df: pd.DataFrame) -> dict:
    if df.empty or len(df) < 55:
        return {}
    close = df["Close"]
    rsi_val = float(compute_rsi(close, 14).iloc[-1])

    # Ripster-style EMA cloud approximations from the video (9/13, 15/30, 30/50)
    fast_bull = bool(ema(close, 9).iloc[-1] > ema(close, 13).iloc[-1])
    med_bull = bool(ema(close, 15).iloc[-1] > ema(close, 30).iloc[-1])
    slow_bull = bool(ema(close, 30).iloc[-1] > ema(close, 50).iloc[-1])

    # Use last completed candle (-2) if available so live ticks don't skew wicks
    candle_row = df.iloc[-2] if len(df) >= 2 else df.iloc[-1]
    candle_label, candle_score, candle_detail = score_candle(candle_row)

    # Approximate recent key levels (20-bar high/low)
    lookback = df.iloc[-21:-1] if len(df) >= 21 else df.iloc[:-1]
    support = float(lookback["Low"].min())
    resistance = float(lookback["High"].max())

    return {
        "Close": float(close.iloc[-1]),
        "RSI": rsi_val,
        "Fast Cloud (9/13)": "BULL" if fast_bull else "BEAR",
        "Med Cloud (15/30)": "BULL" if med_bull else "BEAR",
        "Slow Cloud (30/50)": "BULL" if slow_bull else "BEAR",
        "Candle Label": candle_label,
        "Candle Score": candle_score,
        "Candle Detail": candle_detail,
        "20-Bar Support": support,
        "20-Bar Resistance": resistance,
    }

# -----------------------------------------------------------------------------
# Options Scanner Helpers
# -----------------------------------------------------------------------------
def get_mid_price(row: pd.Series) -> float:
    bid = float(row.get("bid", 0) or 0)
    ask = float(row.get("ask", 0) or 0)
    last = float(row.get("lastPrice", 0) or 0)
    if bid > 0 and ask > 0:
        return (bid + ask) / 2.0
    return last

@st.cache_data(ttl=120)
def scan_csp(ticker_symbol: str, target_roi: float, roi_tol: float, min_dte: int, max_dte: int) -> pd.DataFrame:
    tk = yf.Ticker(ticker_symbol)
    hist = tk.history(period="5d")
    if hist.empty:
        return pd.DataFrame()
    spot = float(hist["Close"].iloc[-1])

    rows = []
    now = datetime.now()
    for exp in tk.options:
        dte = (datetime.strptime(exp, "%Y-%m-%d") - now).days
        if not (min_dte <= dte <= max_dte):
            continue
        try:
            puts = tk.option_chain(exp).puts
        except Exception:
            continue
        for _, r in puts.iterrows():
            strike = float(r["strike"])
            if strike >= spot:
                continue
            prem = get_mid_price(r)
            if prem <= 0:
                continue
            collateral = strike * 100.0
            roi = (prem * 100.0) / collateral
            if abs(roi - target_roi) <= roi_tol:
                be = strike - prem
                cushion = ((spot - be) / spot) * 100.0
                rows.append({
                    "Exp": exp,
                    "DTE": dte,
                    "Strike": strike,
                    "Mid Prem": round(prem, 2),
                    "Credit ($)": round(prem * 100, 0),
                    "Collateral ($)": round(collateral, 0),
                    "ROI %": round(roi * 100, 2),
                    "Breakeven": round(be, 2),
                    "Cushion %": round(cushion, 2),
                })

    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(by="Cushion %", ascending=False).reset_index(drop=True)

@st.cache_data(ttl=120)
def scan_credit_spreads(
    ticker_symbol: str,
    side: str,  # "Put Credit Spread" or "Call Credit Spread"
    width: float,
    target_roi: float,
    roi_tol: float,
    min_dte: int,
    max_dte: int,
) -> pd.DataFrame:
    tk = yf.Ticker(ticker_symbol)
    hist = tk.history(period="5d")
    if hist.empty:
        return pd.DataFrame()
    spot = float(hist["Close"].iloc[-1])

    rows = []
    now = datetime.now()
    for exp in tk.options:
        dte = (datetime.strptime(exp, "%Y-%m-%d") - now).days
        if not (min_dte <= dte <= max_dte):
            continue
        try:
            chain = tk.option_chain(exp)
            opts = chain.puts if side == "Put Credit Spread" else chain.calls
        except Exception:
            continue

        # Map strike -> mid price for fast lookup
        price_map = {float(r["strike"]): get_mid_price(r) for _, r in opts.iterrows()}
        strikes = sorted(price_map.keys())

        for s_strike in strikes:
            if side == "Put Credit Spread":
                if s_strike >= spot:
                    continue
                l_strike = round(s_strike - width, 2)
                if l_strike not in price_map:
                    continue
                s_prem, l_prem = price_map[s_strike], price_map[l_strike]
                net_credit = s_prem - l_prem
                if net_credit <= 0 or net_credit >= width:
                    continue
                be = s_strike - net_credit
                cushion = ((spot - be) / spot) * 100.0
            else:  # Call Credit Spread
                if s_strike <= spot:
                    continue
                l_strike = round(s_strike + width, 2)
                if l_strike not in price_map:
                    continue
                s_prem, l_prem = price_map[s_strike], price_map[l_strike]
                net_credit = s_prem - l_prem
                if net_credit <= 0 or net_credit >= width:
                    continue
                be = s_strike + net_credit
                cushion = ((be - spot) / spot) * 100.0

            collateral = width * 100.0
            credit_dollars = net_credit * 100.0
            max_loss = collateral - credit_dollars
            roi = credit_dollars / collateral  # Return on spread width collateral

            if abs(roi - target_roi) <= roi_tol:
                rows.append({
                    "Exp": exp,
                    "DTE": dte,
                    "Short": s_strike,
                    "Long": l_strike,
                    "Credit ($)": round(credit_dollars, 0),
                    "Max Loss ($)": round(max_loss, 0),
                    "ROI %": round(roi * 100, 2),
                    "Breakeven": round(be, 2),
                    "Cushion %": round(cushion, 2),
                })

    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values(by="Cushion %", ascending=False).reset_index(drop=True)

# -----------------------------------------------------------------------------
# Sidebar Controls
# -----------------------------------------------------------------------------
st.sidebar.header("GuacClone Controls")
ticker = st.sidebar.selectbox("Ticker", ["QQQ", "TQQQ", "GOOGL", "MSFT", "SPY", "XSP", "Custom"], index=0)
if ticker == "Custom":
    ticker = st.sidebar.text_input("Enter Ticker", value="QQQ").upper().strip()

strategy = st.sidebar.selectbox("Strategy", ["Put Credit Spread", "Call Credit Spread", "Cash-Secured Put (CSP)"])

min_dte, max_dte = st.sidebar.slider("DTE Window", min_value=5, max_value=60, value=(20, 40))

if strategy == "Cash-Secured Put (CSP)":
    target_roi_pct = st.sidebar.slider("Target ROI % on Collateral", 1.0, 15.0, 5.0, step=0.5)
    roi_tol_pct = st.sidebar.slider("ROI Tolerance (±%)", 0.5, 5.0, 1.5, step=0.5)
    spread_width = None
else:
    spread_width = st.sidebar.selectbox("Spread Width ($)", [1.0, 2.0, 5.0, 10.0], index=2)
    target_roi_pct = st.sidebar.slider("Target ROI % on Width", 2.0, 35.0, 10.0, step=1.0)
    roi_tol_pct = st.sidebar.slider("ROI Tolerance (±%)", 1.0, 10.0, 2.5, step=0.5)

run_scan = st.sidebar.button("Run / Refresh Scan", type="primary")

# -----------------------------------------------------------------------------
# Main Dashboard
# -----------------------------------------------------------------------------
st.title(f"GuacClone Dashboard — {ticker}")

with st.spinner("Loading multi-timeframe technicals..."):
    mtf_data = {}
    for tf in ["4H", "1D", "1W"]:
        df_tf = get_mtf_dataframe(ticker, tf)
        mtf_data[tf] = analyze_timeframe(df_tf)

if mtf_data.get("1D"):
    spot_price = mtf_data["1D"]["Close"]
    st.metric(f"{ticker} Last Price", f"${spot_price:,.2f}")

# Section 1: Multi-Timeframe RSI, EMA Clouds & Candle Scorer
st.subheader("1. Multi-Timeframe Confluence (4H / Daily / Weekly)")
cols = st.columns(3)

for i, tf in enumerate(["4H", "1D", "1W"]):
    info = mtf_data.get(tf, {})
    with cols[i]:
        st.markdown(f"### {tf} Chart")
        if not info:
            st.warning("Not enough data")
            continue

        rsi = info["RSI"]
        rsi_tag = "🟢 OVERSOLD" if rsi <= 35 else ("🔴 OVERBOUGHT" if rsi >= 65 else "⚪ NEUTRAL")
        st.metric("RSI (14)", f"{rsi:.1f}", rsi_tag)

        st.write(f"**Fast Cloud (9/13):** {info['Fast Cloud (9/13)']}")
        st.write(f"**Med Cloud (15/30):** {info['Med Cloud (15/30)']}")
        st.write(f"**Slow Cloud (30/50):** {info['Slow Cloud (30/50)']}")
        st.write(f"**Candle Bias:** `{info['Candle Label']}` ({info['Candle Score']:+d})")
        st.caption(info["Candle Detail"])
        st.caption(f"20-Bar Support: ${info['20-Bar Support']:.2f} | Resistance: ${info['20-Bar Resistance']:.2f}")

# Quick Go / No-Go Summary
if mtf_data.get("1D") and mtf_data.get("4H"):
    d_rsi = mtf_data["1D"]["RSI"]
    h4_rsi = mtf_data["4H"]["RSI"]
    bull_clouds_1d = sum(
        mtf_data["1D"][k] == "BULL" for k in ["Fast Cloud (9/13)", "Med Cloud (15/30)", "Slow Cloud (30/50)"]
    )
    if strategy in ["Put Credit Spread", "Cash-Secured Put (CSP)"]:
        if d_rsi <= 35 or h4_rsi <= 35:
            st.success("✅ **Setup Check:** RSI oversold alignment detected — favorable zone for bullish put selling / assignment.")
        elif bull_clouds_1d == 0:
            st.warning("⚠️ **Setup Check:** All 3 Daily EMA clouds are bearish. Wait for RSI ≤ 30 before selling bullish puts.")
        else:
            st.info("ℹ️ **Setup Check:** No extreme RSI discount yet. Check key support alignment before entering.")
    else:
        if d_rsi >= 65 or h4_rsi >= 65:
            st.success("✅ **Setup Check:** RSI overbought alignment detected — favorable zone for bearish call credit spreads.")
        else:
            st.info("ℹ️ **Setup Check:** RSI is not overbought yet. Be cautious placing bearish spreads without key resistance.")

st.divider()

# Section 2: Options Chain Scanner
st.subheader(f"2. {strategy} Scanner (~{target_roi_pct:.1f}% Target ROI)")
with st.spinner(f"Scanning {ticker} options chain..."):
    if strategy == "Cash-Secured Put (CSP)":
        results_df = scan_csp(
            ticker,
            target_roi=target_roi_pct / 100.0,
            roi_tol=roi_tol_pct / 100.0,
            min_dte=min_dte,
            max_dte=max_dte,
        )
    else:
        results_df = scan_credit_spreads(
            ticker,
            side=strategy,
            width=spread_width,
            target_roi=target_roi_pct / 100.0,
            roi_tol=roi_tol_pct / 100.0,
            min_dte=min_dte,
            max_dte=max_dte,
        )

if results_df.empty:
    st.warning("No contracts matched your current ROI / DTE filter. Try widening the ROI tolerance or adjusting the spread width.")
else:
    st.dataframe(results_df.head(25), use_container_width=True, hide_index=True)

st.divider()

# Section 3: Lightweight Trade Log (CSV Export)
st.subheader("3. Quick Trade Journal Export")
if not results_df.empty:
    csv_data = results_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download Scan Results as CSV",
        data=csv_data,
        file_name=f"{ticker}_{strategy.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.csv",
        mime="text/csv",
    )
