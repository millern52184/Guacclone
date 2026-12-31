import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime

st.set_page_config(page_title="GuacClone Scanner", layout="wide", initial_sidebar_state="collapsed")

# -----------------------------------------------------------------------------
# Custom Dark-Mode Styling (matching the teal/navy card UI)
# -----------------------------------------------------------------------------
st.markdown("""
<style>
    /* Main background */
    .stApp {
        background-color: #0b1117;
        color: #e6edf3;
    }
    /* Hide default header/sidebar clutter */
    header[data-testid="stHeader"] {background: transparent;}
    section[data-testid="stSidebar"] {display: none;}
    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1180px;
    }
    /* Labels */
    .control-label {
        font-size: 0.85rem;
        color: #8b949e;
        margin-bottom: 0.35rem;
        margin-top: 0.8rem;
        font-weight: 500;
    }
    /* Text input */
    div[data-testid="stTextInput"] input {
        background-color: #111822 !important;
        border: 1px solid #253041 !important;
        color: #f0f6fc !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
        font-size: 0.95rem !important;
        height: 44px !important;
    }
    /* Scan Button */
    div[data-testid="stButton"] button {
        border-radius: 8px !important;
        font-weight: 600 !important;
        border: 1px solid #253041 !important;
        background-color: #131b26 !important;
        color: #c9d1d9 !important;
        transition: all 0.15s ease;
    }
    div[data-testid="stButton"] button:hover {
        border-color: #2dd4bf !important;
        color: #ffffff !important;
    }
    /* Primary / Active Teal Buttons */
    div[data-testid="stButton"] button[kind="primary"] {
        background-color: #2dd4bf !important;
        color: #06211e !important;
        border: 1px solid #2dd4bf !important;
        font-weight: 700 !important;
    }
    div[data-testid="stButton"] button[kind="primary"]:hover {
        background-color: #5eead4 !important;
        border-color: #5eead4 !important;
    }
    /* Results header bar */
    .results-header {
        display: flex;
        align-items: center;
        gap: 12px;
        margin-top: 1.8rem;
        margin-bottom: 1rem;
    }
    .rh-ticker {
        font-size: 1.25rem;
        font-weight: 800;
        color: #f0f6fc;
        letter-spacing: 0.3px;
    }
    .rh-price {
        font-size: 1.05rem;
        color: #8b949e;
        font-weight: 500;
    }
    .rh-pill {
        background-color: #16202c;
        border: 1px solid #253041;
        color: #c9d1d9;
        padding: 3px 12px;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
    }
    /* Expiration Result Cards */
    .spread-card {
        background-color: #111822;
        border: 1px solid #222c3a;
        border-radius: 12px;
        padding: 16px 18px;
        margin-bottom: 12px;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }
    .card-date {
        font-size: 1.05rem;
        font-weight: 700;
        color: #f0f6fc;
        margin-bottom: 14px;
    }
    .card-dte {
        font-size: 0.85rem;
        font-weight: 500;
        color: #8b949e;
        margin-left: 6px;
    }
    .strike-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 8px;
    }
    .strike-lbl {
        font-size: 0.82rem;
        color: #8b949e;
    }
    .strike-short {
        font-size: 1.15rem;
        font-weight: 800;
        color: #f87171;
        font-family: "SFMono-Regular", Consolas, monospace;
    }
    .strike-long {
        font-size: 1.15rem;
        font-weight: 800;
        color: #2dd4bf;
        font-family: "SFMono-Regular", Consolas, monospace;
    }
    .card-divider {
        border-top: 1px solid #1e293b;
        margin: 12px 0 10px 0;
    }
    .inline-stats {
        display: flex;
        justify-content: space-between;
        font-size: 0.78rem;
        margin-bottom: 10px;
        gap: 6px;
    }
    .st-lbl { color: #8b949e; }
    .st-green { color: #34d399; font-weight: 700; font-family: monospace; }
    .st-red { color: #f87171; font-weight: 700; font-family: monospace; }
    .st-white { color: #e6edf3; font-weight: 700; font-family: monospace; }
    .kv-row {
        display: flex;
        justify-content: space-between;
        font-size: 0.82rem;
        margin-bottom: 5px;
    }
    .kv-lbl { color: #8b949e; }
    .kv-val { color: #e6edf3; font-weight: 600; font-family: monospace; }
    .kv-cop { color: #34d399; font-weight: 700; font-family: monospace; }
    .kv-be { color: #2dd4bf; font-weight: 700; font-family: monospace; }
    .match-badge {
        display: inline-block;
        margin-top: 10px;
        background-color: rgba(16, 185, 129, 0.14);
        border: 1px solid rgba(16, 185, 129, 0.35);
        color: #34d399;
        font-size: 0.72rem;
        font-weight: 600;
        padding: 3px 10px;
        border-radius: 999px;
    }
    .confluence-pill {
        background-color: #111822;
        border: 1px solid #222c3a;
        border-radius: 10px;
        padding: 10px 14px;
        font-size: 0.82rem;
        margin-top: 10px;
    }
</style>
""", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# Session State Initialization
# -----------------------------------------------------------------------------
if "direction" not in st.session_state:
    st.session_state.direction = "Put Credit Spread"
if "target_roi" not in st.session_state:
    st.session_state.target_roi = 10
if "collateral" not in st.session_state:
    st.session_state.collateral = 500
if "ticker" not in st.session_state:
    st.session_state.ticker = "GOOGL"
if "page" not in st.session_state:
    st.session_state.page = 0

# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def get_mid(row: pd.Series) -> float:
    bid = float(row.get("bid", 0) or 0)
    ask = float(row.get("ask", 0) or 0)
    last = float(row.get("lastPrice", 0) or 0)
    if bid > 0 and ask > 0:
        return (bid + ask) / 2.0
    return last

def compute_rsi(series: pd.Series, period: int = 14) -> float:
    delta = series.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return float((100 - (100 / (1 + rs))).iloc[-1])

@st.cache_data(ttl=120)
def scan_best_per_expiration(symbol: str, direction: str, target_roi_pct: int, collateral_dollars: int):
    tk = yf.Ticker(symbol)
    hist = tk.history(period="5d")
    if hist.empty:
        return None, [], None

    spot = float(hist["Close"].iloc[-1])
    # Quick Daily RSI
    hist_1y = tk.history(period="1y", interval="1d")
    rsi_1d = compute_rsi(hist_1y["Close"]) if len(hist_1y) > 20 else None

    width = collateral_dollars / 100.0
    target_roi = target_roi_pct / 100.0
    now = datetime.now()
    cards = []

    for exp in tk.options:
        dte = (datetime.strptime(exp, "%Y-%m-%d") - now).days
        if dte < 3 or dte > 60:
            continue
        try:
            chain = tk.option_chain(exp)
        except Exception:
            continue

        if direction == "Put Credit Spread":
            opts = chain.puts
            pmap = {float(r["strike"]): get_mid(r) for _, r in opts.iterrows()}
            best = None
            best_diff = 999.0
            for s in sorted(pmap.keys()):
                if s >= spot:
                    continue
                l = round(s - width, 2)
                if l not in pmap:
                    continue
                credit = pmap[s] - pmap[l]
                if credit <= 0 or credit >= width:
                    continue
                roi = credit / width
                diff = abs(roi - target_roi)
                if diff < best_diff:
                    best_diff = diff
                    be = s - credit
                    be_dist = ((spot - be) / spot) * 100.0
                    # Estimate Chance of Profit (COP) roughly from distance/return
                    cop = max(5, min(97, int(round((1.0 - roi) * 100 - 3))))
                    best = {
                        "exp": datetime.strptime(exp, "%Y-%m-%d").strftime("%b %-d, %Y") if hasattr(datetime, "strftime") else exp,
                        "dte": dte,
                        "short": s,
                        "long": l,
                        "credit": round(credit * 100),
                        "loss": round((width - credit) * 100),
                        "collateral": int(collateral_dollars),
                        "roi": round(roi * 100, 1),
                        "cop": cop,
                        "be_dist": round(be_dist, 1),
                        "is_match": abs(roi * 100 - target_roi_pct) <= 2.5,
                    }
            if best:
                cards.append(best)

        elif direction == "Call Credit Spread":
            opts = chain.calls
            pmap = {float(r["strike"]): get_mid(r) for _, r in opts.iterrows()}
            best = None
            best_diff = 999.0
            for s in sorted(pmap.keys()):
                if s <= spot:
                    continue
                l = round(s + width, 2)
                if l not in pmap:
                    continue
                credit = pmap[s] - pmap[l]
                if credit <= 0 or credit >= width:
                    continue
                roi = credit / width
                diff = abs(roi - target_roi)
                if diff < best_diff:
                    best_diff = diff
                    be = s + credit
                    be_dist = ((be - spot) / spot) * 100.0
                    cop = max(5, min(97, int(round((1.0 - roi) * 100 - 3))))
                    best = {
                        "exp": datetime.strptime(exp, "%Y-%m-%d").strftime("%b %-d, %Y"),
                        "dte": dte,
                        "short": s,
                        "long": l,
                        "credit": round(credit * 100),
                        "loss": round((width - credit) * 100),
                        "collateral": int(collateral_dollars),
                        "roi": round(roi * 100, 1),
                        "cop": cop,
                        "be_dist": round(be_dist, 1),
                        "is_match": abs(roi * 100 - target_roi_pct) <= 2.5,
                    }
            if best:
                cards.append(best)

        else:  # Iron Condor (Put Spread + Call Spread combined)
            puts_map = {float(r["strike"]): get_mid(r) for _, r in chain.puts.iterrows()}
            calls_map = {float(r["strike"]): get_mid(r) for _, r in chain.calls.iterrows()}
            # Find OTM put wing and OTM call wing ~10% away or closest match
            p_candidates = [s for s in sorted(puts_map.keys()) if s < spot * 0.94 and round(s - width, 2) in puts_map]
            c_candidates = [s for s in sorted(calls_map.keys()) if s > spot * 1.06 and round(s + width, 2) in calls_map]
            if not p_candidates or not c_candidates:
                continue
            ps = p_candidates[-1]
            pl = round(ps - width, 2)
            cs = c_candidates[0]
            cl = round(cs + width, 2)
            credit = (puts_map[ps] - puts_map[pl]) + (calls_map[cs] - calls_map[cl])
            if credit <= 0 or credit >= width:
                continue
            roi = credit / width
            be_dist = min((spot - (ps - credit)) / spot, ((cs + credit) - spot) / spot) * 100.0
            cop = max(5, min(95, int(round((1.0 - roi) * 100 - 5))))
            cards.append({
                "exp": datetime.strptime(exp, "%Y-%m-%d").strftime("%b %-d, %Y"),
                "dte": dte,
                "short": f"{ps}P/{cs}C",
                "long": f"{pl}P/{cl}C",
                "credit": round(credit * 100),
                "loss": round((width - credit) * 100),
                "collateral": int(collateral_dollars),
                "roi": round(roi * 100, 1),
                "cop": cop,
                "be_dist": round(be_dist, 1),
                "is_match": abs(roi * 100 - target_roi_pct) <= 4.0,
            })

    return spot, cards, rsi_1d

# -----------------------------------------------------------------------------
# Top Control Panel
# -----------------------------------------------------------------------------
st.markdown('<div class="control-label">Ticker</div>', unsafe_allow_html=True)
t_col, b_col = st.columns([5, 1])
with t_col:
    ticker_input = st.text_input("Ticker", value=st.session_state.ticker, label_visibility="collapsed").upper().strip()
with b_col:
    if st.button("🔍 Scan", type="primary", use_container_width=True):
        st.session_state.ticker = ticker_input
        st.session_state.page = 0

if ticker_input != st.session_state.ticker:
    st.session_state.ticker = ticker_input
    st.session_state.page = 0

# Direction pills
st.markdown('<div class="control-label">Direction</div>', unsafe_allow_html=True)
d_cols = st.columns([1.4, 1.4, 1.2, 4])
directions = [
    ("Put Credit Spread", "↗ Put Credit Spread"),
    ("Call Credit Spread", "↘ Call Credit Spread"),
    ("Iron Condor", "⬡ Iron Condor"),
]
for idx, (val, label) in enumerate(directions):
    with d_cols[idx]:
        btn_type = "primary" if st.session_state.direction == val else "secondary"
        if st.button(label, key=f"dir_{val}", type=btn_type, use_container_width=True):
            st.session_state.direction = val
            st.session_state.page = 0
            st.rerun()

# Target Return on Collateral pills
st.markdown('<div class="control-label">Target Return on Collateral</div>', unsafe_allow_html=True)
r_cols = st.columns([0.8, 0.8, 0.8, 0.8, 0.8, 0.8, 5])
for idx, pct in enumerate([5, 10, 15, 20, 25, 30]):
    with r_cols[idx]:
        btn_type = "primary" if st.session_state.target_roi == pct else "secondary"
        if st.button(f"{pct}%", key=f"roi_{pct}", type=btn_type, use_container_width=True):
            st.session_state.target_roi = pct
            st.session_state.page = 0
            st.rerun()

# Collateral per Spread pills
st.markdown('<div class="control-label">Collateral per Spread</div>', unsafe_allow_html=True)
c_cols = st.columns([0.9, 0.9, 0.9, 0.9, 6])
for idx, col_val in enumerate([100, 250, 500, 1000]):
    with c_cols[idx]:
        btn_type = "primary" if st.session_state.collateral == col_val else "secondary"
        if st.button(f"${col_val}", key=f"col_{col_val}", type=btn_type, use_container_width=True):
            st.session_state.collateral = col_val
            st.session_state.page = 0
            st.rerun()

# -----------------------------------------------------------------------------
# Scan & Render Cards
# -----------------------------------------------------------------------------
with st.spinner(f"Scanning {st.session_state.ticker}..."):
    spot, cards, rsi_1d = scan_best_per_expiration(
        st.session_state.ticker,
        st.session_state.direction,
        st.session_state.target_roi,
        st.session_state.collateral,
    )

if spot is None:
    st.error(f"Could not fetch data for **{st.session_state.ticker}**.")
    st.stop()

short_dir = st.session_state.direction.replace(" Credit ", " ")
per_page = 4
total_pages = max(1, (len(cards) + per_page - 1) // per_page)
st.session_state.page = min(st.session_state.page, total_pages - 1)

# Results Header + Pagination
hdr_l, hdr_r = st.columns([5, 1.2])
with hdr_l:
    rsi_badge = ""
    if rsi_1d is not None:
        rsi_color = "#34d399" if rsi_1d <= 35 else ("#f87171" if rsi_1d >= 65 else "#8b949e")
        rsi_badge = f'<span class="rh-pill" style="color:{rsi_color};">1D RSI {rsi_1d:.1f}</span>'
    st.markdown(f"""
    <div class="results-header">
        <span class="rh-ticker">{st.session_state.ticker}</span>
        <span class="rh-price">${spot:,.2f}</span>
        <span class="rh-pill">{short_dir} · {st.session_state.target_roi}% target</span>
        {rsi_badge}
    </div>
    """, unsafe_allow_html=True)

with hdr_r:
    st.markdown("<div style='margin-top: 1.5rem;'></div>", unsafe_allow_html=True)
    p1, p2, p3 = st.columns([1, 1.2, 1])
    with p1:
        if st.button("‹", key="prev_pg", use_container_width=True, disabled=st.session_state.page == 0):
            st.session_state.page -= 1
            st.rerun()
    with p2:
        st.markdown(
            f"<div style='text-align:center; padding-top:6px; color:#8b949e; font-size:0.85rem;'>{st.session_state.page + 1} / {total_pages}</div>",
            unsafe_allow_html=True,
        )
    with p3:
        if st.button("›", key="next_pg", use_container_width=True, disabled=st.session_state.page >= total_pages - 1):
            st.session_state.page += 1
            st.rerun()

# Render 4 Cards Across
if not cards:
    st.info("No spreads matched this exact width/expiration combo right now (common after hours on `yfinance` when bids are zero). Try a different collateral width or ticker.")
else:
    start = st.session_state.page * per_page
    page_cards = cards[start : start + per_page]
    card_cols = st.columns(4)
    for i, c in enumerate(page_cards):
        s_disp = f"${c['short']:g}" if isinstance(c["short"], (int, float)) else c["short"]
        l_disp = f"${c['long']:g}" if isinstance(c["long"], (int, float)) else c["long"]
        badge_html = '<div class="match-badge">✓ Target Match</div>' if c["is_match"] else '<div class="match-badge" style="color:#8b949e; border-color:#253041; background:transparent;">Closest Match</div>'
        with card_cols[i]:
            st.markdown(f"""
            <div class="spread-card">
                <div class="card-date">{c['exp']}<span class="card-dte">({c['dte']}d)</span></div>
                <div class="strike-row">
                    <span class="strike-lbl">Short</span>
                    <span class="strike-short">{s_disp}</span>
                </div>
                <div class="strike-row">
                    <span class="strike-lbl">Long</span>
                    <span class="strike-long">{l_disp}</span>
                </div>
                <div class="card-divider"></div>
                <div class="inline-stats">
                    <div><span class="st-lbl">Credit</span> <span class="st-green">${c['credit']}</span></div>
                    <div><span class="st-lbl">Loss</span> <span class="st-red">${c['loss']}</span></div>
                    <div><span class="st-lbl">Collateral</span> <span class="st-white">${c['collateral']}</span></div>
                </div>
                <div class="kv-row">
                    <span class="kv-lbl">Return</span>
                    <span class="kv-val">{c['roi']:.1f}%</span>
                </div>
                <div class="kv-row">
                    <span class="kv-lbl">COP</span>
                    <span class="kv-cop">{c['cop']}%</span>
                </div>
                <div class="kv-row">
                    <span class="kv-lbl">BE Dist</span>
                    <span class="kv-be">{c['be_dist']:.1f}%</span>
                </div>
                {badge_html}
            </div>
            """, unsafe_allow_html=True)
