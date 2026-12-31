import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime

st.set_page_config(page_title="GuacClone Scanner", layout="wide", initial_sidebar_state="collapsed")

# -----------------------------------------------------------------------------
# Custom Dark-Mode Styling (Mobile-Friendly, Clean Pills)
# -----------------------------------------------------------------------------
st.markdown("""
<style>
    .stApp {
        background-color: #0b1117;
        color: #e6edf3;
    }
    header[data-testid="stHeader"] {background: transparent;}
    section[data-testid="stSidebar"] {display: none;}
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
        max-width: 1180px;
    }
    .control-label {
        font-size: 0.82rem;
        color: #8b949e;
        margin-bottom: 0.3rem;
        margin-top: 0.7rem;
        font-weight: 500;
    }
    div[data-testid="stTextInput"] input {
        background-color: #111822 !important;
        border: 1px solid #253041 !important;
        color: #f0f6fc !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
        font-size: 0.95rem !important;
        height: 44px !important;
    }
    /* Radio pills horizontal styling without radio circles */
    div[data-testid="stRadio"] > div {
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: wrap !important;
        gap: 8px !important;
    }
    div[data-testid="stRadio"] label {
        background-color: #131b26 !important;
        border: 1px solid #253041 !important;
        border-radius: 8px !important;
        padding: 7px 14px !important;
        color: #c9d1d9 !important;
        font-weight: 600 !important;
        font-size: 0.85rem !important;
        cursor: pointer !important;
        transition: all 0.15s ease;
    }
    div[data-testid="stRadio"] label:has(input:checked) {
        background-color: #2dd4bf !important;
        border-color: #2dd4bf !important;
        color: #06211e !important;
        font-weight: 700 !important;
    }
    /* Hide the inner radio circle/dot across Streamlit versions */
    div[data-testid="stRadio"] label > div:first-child,
    div[data-testid="stRadio"] input[type="radio"] {
        display: none !important;
    }
    /* Scan Button */
    div[data-testid="stFormSubmitButton"] button,
    div[data-testid="stButton"] button {
        border-radius: 8px !important;
        font-weight: 700 !important;
        border: 1px solid #2dd4bf !important;
        background-color: #2dd4bf !important;
        color: #06211e !important;
    }
    div[data-testid="stButton"] button[kind="secondary"] {
        background-color: #131b26 !important;
        border: 1px solid #253041 !important;
        color: #c9d1d9 !important;
        font-weight: 600 !important;
    }
    /* Results header bar */
    .results-header {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 10px;
        margin-top: 1.4rem;
        margin-bottom: 1rem;
    }
    .rh-ticker { font-size: 1.25rem; font-weight: 800; color: #f0f6fc; }
    .rh-price { font-size: 1.05rem; color: #8b949e; font-weight: 500; }
    .rh-pill {
        background-color: #16202c;
        border: 1px solid #253041;
        color: #c9d1d9;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        white-space: nowrap;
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
    .card-date { font-size: 1.05rem; font-weight: 700; color: #f0f6fc; margin-bottom: 12px; }
    .card-dte { font-size: 0.85rem; font-weight: 500; color: #8b949e; margin-left: 6px; }
    .strike-row { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
    .strike-lbl { font-size: 0.82rem; color: #8b949e; }
    .strike-short { font-size: 1.05rem; font-weight: 800; color: #f87171; font-family: monospace; }
    .strike-long { font-size: 1.05rem; font-weight: 800; color: #2dd4bf; font-family: monospace; }
    .card-divider { border-top: 1px solid #1e293b; margin: 10px 0 8px 0; }
    .inline-stats { display: flex; justify-content: space-between; font-size: 0.78rem; margin-bottom: 8px; gap: 6px; }
    .st-lbl { color: #8b949e; }
    .st-green { color: #34d399; font-weight: 700; font-family: monospace; }
    .st-red { color: #f87171; font-weight: 700; font-family: monospace; }
    .st-white { color: #e6edf3; font-weight: 700; font-family: monospace; }
    .kv-row { display: flex; justify-content: space-between; font-size: 0.82rem; margin-bottom: 4px; }
    .kv-lbl { color: #8b949e; }
    .kv-val { color: #e6edf3; font-weight: 600; font-family: monospace; }
    .kv-cop { color: #34d399; font-weight: 700; font-family: monospace; }
    .kv-be { color: #2dd4bf; font-weight: 700; font-family: monospace; }
    .match-badge {
        display: inline-block;
        margin-top: 8px;
        background-color: rgba(16, 185, 129, 0.14);
        border: 1px solid rgba(16, 185, 129, 0.35);
        color: #34d399;
        font-size: 0.72rem;
        font-weight: 600;
        padding: 3px 10px;
        border-radius: 999px;
    }
</style>
""", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def get_price(row: pd.Series) -> float:
    bid = float(row.get("bid", 0) or 0)
    ask = float(row.get("ask", 0) or 0)
    last = float(row.get("lastPrice", 0) or 0)
    if bid > 0 and ask > 0:
        return (bid + ask) / 2.0
    if last > 0:
        return last
    if bid > 0:
        return bid
    if ask > 0:
        return ask
    return 0.0

def fmt_exp(exp_str: str) -> str:
    dt = datetime.strptime(exp_str, "%Y-%m-%d")
    return f"{dt.strftime('%b')} {dt.day}, {dt.year}"

def compute_rsi(series: pd.Series, period: int = 14) -> float:
    delta = series.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    val = (100 - (100 / (1 + rs))).iloc[-1]
    return float(val) if pd.notna(val) else 50.0

def find_nearest_strike(strikes: list[float], target: float, max_diff: float = 2.0):
    if not strikes:
        return None
    best = min(strikes, key=lambda x: abs(x - target))
    return best if abs(best - target) <= max_diff else None

@st.cache_data(ttl=120)
def scan_best_per_expiration(symbol: str, direction: str, target_roi_pct: int, collateral_dollars: int):
    tk = yf.Ticker(symbol)
    hist = tk.history(period="5d")
    if hist.empty:
        return None, [], None, "Yahoo Finance returned no price history."

    spot = float(hist["Close"].iloc[-1])
    hist_1y = tk.history(period="1y", interval="1d")
    rsi_1d = compute_rsi(hist_1y["Close"]) if len(hist_1y) > 20 else None

    try:
        all_exps = list(tk.options)
    except Exception as e:
        return spot, [], rsi_1d, f"Could not fetch option expirations: {e}"

    if not all_exps:
        return spot, [], rsi_1d, "Yahoo Finance returned 0 option expirations (common after hours or rate-limited)."

    target_width = collateral_dollars / 100.0
    target_roi = target_roi_pct / 100.0
    now = datetime.now()
    cards = []

    for exp in all_exps:
        dte = (datetime.strptime(exp, "%Y-%m-%d") - now).days
        if dte < 0 or dte > 60:
            continue
        try:
            chain = tk.option_chain(exp)
        except Exception:
            continue

        if direction == "Put Credit Spread":
            pmap = {float(r["strike"]): get_price(r) for _, r in chain.puts.iterrows() if get_price(r) > 0}
            strikes = sorted(pmap.keys())
            best, best_diff = None, 999.0

            for s in strikes:
                if s >= spot:
                    continue
                l = find_nearest_strike(strikes, s - target_width, max_diff=max(1.5, target_width * 0.5))
                if l is None or l >= s:
                    continue
                width = round(s - l, 2)
                credit = pmap[s] - pmap[l]
                if credit <= 0.01 or credit >= width:
                    continue
                roi = credit / width
                diff = abs(roi - target_roi)
                if diff < best_diff:
                    best_diff = diff
                    be = s - credit
                    be_dist = ((spot - be) / spot) * 100.0
                    cop = max(5, min(97, int(round((1.0 - roi) * 100 - 3))))
                    best = {
                        "exp": fmt_exp(exp),
                        "dte": dte,
                        "short": f"${s:g}",
                        "long": f"${l:g}",
                        "credit": round(credit * 100),
                        "loss": round((width - credit) * 100),
                        "collateral": round(width * 100),
                        "roi": round(roi * 100, 1),
                        "cop": cop,
                        "be_dist": round(be_dist, 1),
                        "is_match": abs(roi * 100 - target_roi_pct) <= 3.5,
                    }
            if best:
                cards.append(best)

        elif direction == "Call Credit Spread":
            cmap = {float(r["strike"]): get_price(r) for _, r in chain.calls.iterrows() if get_price(r) > 0}
            strikes = sorted(cmap.keys())
            best, best_diff = None, 999.0

            for s in strikes:
                if s <= spot:
                    continue
                l = find_nearest_strike(strikes, s + target_width, max_diff=max(1.5, target_width * 0.5))
                if l is None or l <= s:
                    continue
                width = round(l - s, 2)
                credit = cmap[s] - cmap[l]
                if credit <= 0.01 or credit >= width:
                    continue
                roi = credit / width
                diff = abs(roi - target_roi)
                if diff < best_diff:
                    best_diff = diff
                    be = s + credit
                    be_dist = ((be - spot) / spot) * 100.0
                    cop = max(5, min(97, int(round((1.0 - roi) * 100 - 3))))
                    best = {
                        "exp": fmt_exp(exp),
                        "dte": dte,
                        "short": f"${s:g}",
                        "long": f"${l:g}",
                        "credit": round(credit * 100),
                        "loss": round((width - credit) * 100),
                        "collateral": round(width * 100),
                        "roi": round(roi * 100, 1),
                        "cop": cop,
                        "be_dist": round(be_dist, 1),
                        "is_match": abs(roi * 100 - target_roi_pct) <= 3.5,
                    }
            if best:
                cards.append(best)

        else:  # Iron Condor
            pmap = {float(r["strike"]): get_price(r) for _, r in chain.puts.iterrows() if get_price(r) > 0}
            cmap = {float(r["strike"]): get_price(r) for _, r in chain.calls.iterrows() if get_price(r) > 0}
            p_strikes = sorted([s for s in pmap.keys() if s < spot * 0.995])
            c_strikes = sorted([s for s in cmap.keys() if s > spot * 1.005])

            best, best_diff = None, 999.0
            for pct_otm in [0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.10]:
                ps = find_nearest_strike(p_strikes, spot * (1 - pct_otm), max_diff=spot * 0.03)
                cs = find_nearest_strike(c_strikes, spot * (1 + pct_otm), max_diff=spot * 0.03)
                if ps is None or cs is None:
                    continue
                pl = find_nearest_strike(p_strikes, ps - target_width, max_diff=max(1.5, target_width * 0.6))
                cl = find_nearest_strike(c_strikes, cs + target_width, max_diff=max(1.5, target_width * 0.6))
                if pl is None or cl is None or pl >= ps or cl <= cs:
                    continue
                width = max(round(ps - pl, 2), round(cl - cs, 2))
                credit = (pmap[ps] - pmap[pl]) + (cmap[cs] - cmap[cl])
                if credit <= 0.02 or credit >= width:
                    continue
                roi = credit / width
                diff = abs(roi - target_roi)
                if diff < best_diff:
                    best_diff = diff
                    be_dist = min((spot - (ps - credit)) / spot, ((cs + credit) - spot) / spot) * 100.0
                    cop = max(5, min(95, int(round((1.0 - roi) * 100 - 5))))
                    best = {
                        "exp": fmt_exp(exp),
                        "dte": dte,
                        "short": f"${ps:g}P / ${cs:g}C",
                        "long": f"${pl:g}P / ${cl:g}C",
                        "credit": round(credit * 100),
                        "loss": round((width - credit) * 100),
                        "collateral": round(width * 100),
                        "roi": round(roi * 100, 1),
                        "cop": cop,
                        "be_dist": round(be_dist, 1),
                        "is_match": abs(roi * 100 - target_roi_pct) <= 4.5,
                    }
            if best:
                cards.append(best)

    return spot, cards, rsi_1d, None

# -----------------------------------------------------------------------------
# Top Control Panel
# -----------------------------------------------------------------------------
with st.form("scan_form", border=False):
    st.markdown('<div class="control-label">Ticker</div>', unsafe_allow_html=True)
    t_col, b_col = st.columns([4, 1])
    with t_col:
        ticker_input = st.text_input("Ticker", value="QQQ", label_visibility="collapsed").upper().strip()
    with b_col:
        st.form_submit_button("🔍 Scan", use_container_width=True)

st.markdown('<div class="control-label">Direction</div>', unsafe_allow_html=True)
direction = st.radio(
    "Direction",
    ["Put Credit Spread", "Call Credit Spread", "Iron Condor"],
    horizontal=True,
    label_visibility="collapsed",
)

st.markdown('<div class="control-label">Target Return on Collateral</div>', unsafe_allow_html=True)
target_roi_str = st.radio(
    "Target Return",
    ["5%", "10%", "15%", "20%", "25%", "30%"],
    index=1,
    horizontal=True,
    label_visibility="collapsed",
)
target_roi = int(target_roi_str.replace("%", ""))

st.markdown('<div class="control-label">Collateral per Spread</div>', unsafe_allow_html=True)
collateral_str = st.radio(
    "Collateral",
    ["$100", "$250", "$500", "$1000"],
    index=2,
    horizontal=True,
    label_visibility="collapsed",
)
collateral = int(collateral_str.replace("$", ""))

# -----------------------------------------------------------------------------
# Scan & Render Cards
# -----------------------------------------------------------------------------
if "page" not in st.session_state:
    st.session_state.page = 0

with st.spinner(f"Scanning {ticker_input}..."):
    spot, cards, rsi_1d, diag_msg = scan_best_per_expiration(ticker_input, direction, target_roi, collateral)

if spot is None:
    st.error(f"Could not fetch data for **{ticker_input}**: {diag_msg}")
    st.stop()

short_dir = direction.replace(" Credit ", " ")
per_page = 4
total_pages = max(1, (len(cards) + per_page - 1) // per_page)
st.session_state.page = min(st.session_state.page, total_pages - 1)

rsi_badge = ""
if rsi_1d is not None:
    rsi_color = "#34d399" if rsi_1d <= 35 else ("#f87171" if rsi_1d >= 65 else "#8b949e")
    rsi_badge = f'<span class="rh-pill" style="color:{rsi_color};">1D RSI {rsi_1d:.1f}</span>'

st.markdown(f"""
<div class="results-header">
    <span class="rh-ticker">{ticker_input}</span>
    <span class="rh-price">${spot:,.2f}</span>
    <span class="rh-pill">{short_dir} · {target_roi}% target</span>
    {rsi_badge}
</div>
""", unsafe_allow_html=True)

if diag_msg:
    st.warning(f"Note: {diag_msg}")

if not cards:
    st.info("No spreads matched from Yahoo Finance right now. Since it's after market hours, `yfinance` frequently drops option chains or reports zero prices until the market opens.")
else:
    p1, p2, p3 = st.columns([1, 2, 1])
    with p1:
        if st.button("‹ Prev", type="secondary", use_container_width=True, disabled=st.session_state.page == 0):
            st.session_state.page -= 1
            st.rerun()
    with p2:
        st.markdown(
            f"<div style='text-align:center; padding-top:8px; color:#8b949e; font-size:0.85rem;'>Page {st.session_state.page + 1} of {total_pages} ({len(cards)} expirations)</div>",
            unsafe_allow_html=True,
        )
    with p3:
        if st.button("Next ›", type="secondary", use_container_width=True, disabled=st.session_state.page >= total_pages - 1):
            st.session_state.page += 1
            st.rerun()

    start = st.session_state.page * per_page
    page_cards = cards[start : start + per_page]
    card_cols = st.columns(len(page_cards))
    for i, c in enumerate(page_cards):
        badge_html = (
            '<div class="match-badge">✓ Target Match</div>'
            if c["is_match"]
            else '<div class="match-badge" style="color:#8b949e; border-color:#253041; background:transparent;">Closest Match</div>'
        )
        with card_cols[i]:
            st.markdown(f"""
            <div class="spread-card">
                <div class="card-date">{c['exp']}<span class="card-dte">({c['dte']}d)</span></div>
                <div class="strike-row">
                    <span class="strike-lbl">Short</span>
                    <span class="strike-short">{c['short']}</span>
                </div>
                <div class="strike-row">
                    <span class="strike-lbl">Long</span>
                    <span class="strike-long">{c['long']}</span>
                </div>
                <div class="card-divider"></div>
                <div class="inline-stats">
                    <div><span class="st-lbl">Credit</span> <span class="st-green">${c['credit']}</span></div>
                    <div><span class="st-lbl">Loss</span> <span class="st-red">${c['loss']}</span></div>
                    <div><span class="st-lbl">Collat</span> <span class="st-white">${c['collateral']}</span></div>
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
