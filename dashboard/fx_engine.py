#!/usr/bin/env python3
"""FX, Metals (XAUUSD/XAGUSD), and Crypto (BTCUSD) Multi-Skill Engine.

Zero-dependency standard-library engine powering all trading workflows for
XAUUSD, BTCUSD, and Major Currency Pairs without US stock dependencies.
"""

import concurrent.futures
import datetime as dt
import hashlib
import json
import math
import os
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

DASHBOARD_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(DASHBOARD_DIR)
TRADER_DIR = os.path.join(ROOT, "trader")
CACHE_DIR = os.path.join(DASHBOARD_DIR, ".cache")

UA = "Mozilla/5.0 (compatible; fx-trader-dashboard/2.0)"

# Canonical Indices, Metals, Crypto, and FX universe (NO US equities)
INSTRUMENTS = [
    {"symbol": "NAS100", "yahoo": "NQ=F",     "tv": "PEPPERSTONE:NAS100", "name": "Nasdaq 100 / USD",      "category": "Indices",  "decimals": 2, "pip": 1.00,   "lot_units": 1,      "unit": "cts",  "mode_247": False},
    {"symbol": "XAUUSD", "yahoo": "GC=F",     "tv": "OANDA:XAUUSD",       "name": "Spot Gold / USD",       "category": "Metals",   "decimals": 2, "pip": 0.10,   "lot_units": 100,    "unit": "oz",   "mode_247": False},
    {"symbol": "XAGUSD", "yahoo": "SI=F",     "tv": "OANDA:XAGUSD",       "name": "Spot Silver / USD",     "category": "Metals",   "decimals": 3, "pip": 0.01,   "lot_units": 5000,   "unit": "oz",   "mode_247": False},
    {"symbol": "BTCUSD", "yahoo": "BTC-USD",  "tv": "COINBASE:BTCUSD",    "name": "Bitcoin / USD",         "category": "Crypto",   "decimals": 2, "pip": 1.00,   "lot_units": 1,      "unit": "BTC",  "mode_247": True},
    {"symbol": "ETHUSD", "yahoo": "ETH-USD",  "tv": "COINBASE:ETHUSD",    "name": "Ethereum / USD",        "category": "Crypto",   "decimals": 2, "pip": 0.10,   "lot_units": 1,      "unit": "ETH",  "mode_247": True},
    {"symbol": "EURUSD", "yahoo": "EURUSD=X", "tv": "OANDA:EURUSD",       "name": "Euro / US Dollar",      "category": "Major FX", "decimals": 5, "pip": 0.0001, "lot_units": 100000, "unit": "EUR",  "mode_247": False},
    {"symbol": "GBPUSD", "yahoo": "GBPUSD=X", "tv": "OANDA:GBPUSD",       "name": "British Pound / USD",   "category": "Major FX", "decimals": 5, "pip": 0.0001, "lot_units": 100000, "unit": "GBP",  "mode_247": False},
    {"symbol": "USDJPY", "yahoo": "USDJPY=X", "tv": "OANDA:USDJPY",       "name": "US Dollar / Yen",       "category": "Major FX", "decimals": 3, "pip": 0.01,   "lot_units": 100000, "unit": "USD",  "mode_247": False},
    {"symbol": "USDCHF", "yahoo": "USDCHF=X", "tv": "OANDA:USDCHF",       "name": "US Dollar / Swiss Fr",  "category": "Major FX", "decimals": 5, "pip": 0.0001, "lot_units": 100000, "unit": "USD",  "mode_247": False},
    {"symbol": "AUDUSD", "yahoo": "AUDUSD=X", "tv": "OANDA:AUDUSD",       "name": "Australian Dollar/USD", "category": "Major FX", "decimals": 5, "pip": 0.0001, "lot_units": 100000, "unit": "AUD",  "mode_247": False},
    {"symbol": "USDCAD", "yahoo": "USDCAD=X", "tv": "OANDA:USDCAD",       "name": "US Dollar / Canadian",  "category": "Major FX", "decimals": 5, "pip": 0.0001, "lot_units": 100000, "unit": "USD",  "mode_247": False},
    {"symbol": "NZDUSD", "yahoo": "NZDUSD=X", "tv": "OANDA:NZDUSD",       "name": "New Zealand Dollar/USD","category": "Major FX", "decimals": 5, "pip": 0.0001, "lot_units": 100000, "unit": "NZD",  "mode_247": False},
    {"symbol": "EURGBP", "yahoo": "EURGBP=X", "tv": "OANDA:EURGBP",       "name": "Euro / British Pound",  "category": "Cross FX", "decimals": 5, "pip": 0.0001, "lot_units": 100000, "unit": "EUR",  "mode_247": False},
    {"symbol": "EURJPY", "yahoo": "EURJPY=X", "tv": "OANDA:EURJPY",       "name": "Euro / Japanese Yen",   "category": "Cross FX", "decimals": 3, "pip": 0.01,   "lot_units": 100000, "unit": "EUR",  "mode_247": False},
    {"symbol": "GBPJPY", "yahoo": "GBPJPY=X", "tv": "OANDA:GBPJPY",       "name": "British Pound / Yen",   "category": "Cross FX", "decimals": 3, "pip": 0.01,   "lot_units": 100000, "unit": "GBP",  "mode_247": False},
]
BY_SYMBOL = {i["symbol"]: i for i in INSTRUMENTS}

MACRO_TAGS = [
    ("central-bank", r"\bFed\b|\bFOMC\b|\bECB\b|\bBoE\b|\bBoJ\b|\bPowell\b|\bLagarde\b|\brate cut|\brate hike|\binterest rate"),
    ("inflation",    r"\bCPI\b|\bPPI\b|\bPCE\b|\binflation\b|\bpayrolls\b|\bNFP\b|\bGDP\b|\bjobs\b"),
    ("gold-metals",  r"\bgold\b|\bbullion\b|\bsilver\b|\bXAU\b|\bprecious metal"),
    ("crypto",       r"\bBitcoin\b|\bBTC\b|\bcrypto\b|\bETF\b|\bhalving\b|\bSEC\b|\bblockchain"),
    ("fx-macro",     r"\bdollar\b|\bUSD\b|\beuro\b|\bEUR\b|\byen\b|\bJPY\b|\bpound\b|\bGBP\b|\byield|\btreasury"),
    ("geopolitics",  r"\btariff|\bsanction|\bwar\b|\bconflict|\bcentral bank|\bOPEC\b"),
]

DEFAULT_FX_CONFIG = {
    "budget": 10000,
    "cash_buffer_pct": 10,
    "max_position_pct": 50,
    "max_order_usd": 8000,
    "min_order_usd": 10,
    "max_loss_per_trade_usd": 100,
    "max_daily_loss_usd": 300,
    "max_trades_per_day": 5,
    "max_orders_per_day": 15,
    "min_reward_risk": 1.0,
    "require_stop": True,
    "allow_short": True,
    "paper": True,
    "broker": "paper-fx",
    "blocked": [],
    "default_session": "auto",
}


def get_inst(symbol):
    s = (symbol or "XAUUSD").upper().strip()
    if s in BY_SYMBOL:
        return BY_SYMBOL[s]
    # Support raw Yahoo symbols or custom FX pairs
    if re.match(r"^[A-Z]{6}$", s):
        dec = 3 if s.endswith("JPY") else 5
        pip = 0.01 if s.endswith("JPY") else 0.0001
        return {"symbol": s, "yahoo": s + "=X", "name": s[:3] + " / " + s[3:], "category": "FX", "decimals": dec, "pip": pip, "lot_units": 100000, "unit": s[:3], "mode_247": False}
    return BY_SYMBOL["XAUUSD"]


def r_inst(val, inst):
    return round(float(val), inst["decimals"])


def ensure_fx_workspace():
    os.makedirs(TRADER_DIR, exist_ok=True)
    os.makedirs(os.path.join(TRADER_DIR, "state"), exist_ok=True)
    os.makedirs(CACHE_DIR, exist_ok=True)
    cfg_path = os.path.join(TRADER_DIR, "config.json")
    if not os.path.isfile(cfg_path):
        write_json("config.json", DEFAULT_FX_CONFIG)
    else:
        cfg = read_json("config.json", {})
        # Migrate legacy US stock defaults seamlessly if untouched
        if cfg.get("sec_user_agent") == "Your Name you@example.com" and "allow_short" in cfg and not cfg.get("allow_short"):
            merged = dict(DEFAULT_FX_CONFIG)
            merged.update({k: v for k, v in cfg.items() if k not in ("sec_user_agent", "allow_short", "pdt_guard", "no_entries_before", "no_entries_after", "flat_by")})
            merged["allow_short"] = True
            write_json("config.json", merged)


def read_json(rel_path, default=None):
    path = os.path.join(TRADER_DIR, rel_path)
    if not os.path.isfile(path):
        return default
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def write_json(rel_path, data):
    path = os.path.join(TRADER_DIR, rel_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")


# ---------------------------------------------------------------- Session & Clocks

IST_TZ = dt.timezone(dt.timedelta(hours=5, minutes=30))


def fmt_ist(d=None, with_date=True):
    """Format UTC/aware datetime in IST (Asia/Kolkata, UTC+05:30)."""
    t = d or dt.datetime.now(dt.timezone.utc)
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    ist = t.astimezone(IST_TZ)
    return ist.strftime("%Y-%m-%d %H:%M IST" if with_date else "%H:%M IST")


def global_sessions(now_utc=None):
    """Return status of Sydney, Tokyo, London, New York FX sessions in IST + 24/7 Crypto."""
    now = now_utc or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=dt.timezone.utc)
    wd = now.weekday()  # 0=Mon .. 6=Sun
    hhmm = now.hour + now.minute / 60.0
    # FX weekend check: Friday 22:00 UTC to Sunday 22:00 UTC
    fx_open = not ((wd == 4 and hhmm >= 22.0) or wd == 5 or (wd == 6 and hhmm < 22.0))

    def win(start_h, end_h):
        if not fx_open:
            return False
        if start_h < end_h:
            return start_h <= hhmm < end_h
        return hhmm >= start_h or hhmm < end_h

    sessions = [
        {"id": "sydney",   "name": "Sydney",   "hours": "03:30–12:30 IST", "open": win(22, 7),  "anchor_h": 22},
        {"id": "tokyo",    "name": "Tokyo",    "hours": "05:30–14:30 IST", "open": win(0, 9),   "anchor_h": 0},
        {"id": "london",   "name": "London",   "hours": "13:30–22:30 IST", "open": win(8, 17),  "anchor_h": 8},
        {"id": "newyork",  "name": "New York", "hours": "18:30–03:30 IST", "open": win(13, 22), "anchor_h": 13},
    ]
    active = [s["name"] for s in sessions if s["open"]]
    return {
        "ist": fmt_ist(now),
        "utc": now.strftime("%Y-%m-%d %H:%M UTC"),
        "fx_open": fx_open,
        "crypto_open": True,
        "active_sessions": active,
        "overlap": ("London" in active and "New York" in active) or ("Tokyo" in active and "London" in active),
        "sessions": sessions,
    }


def resolve_session_start(session_key, now_utc):
    """Return UTC datetime for the opening of the selected trading session."""
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=dt.timezone.utc)
    anchors = {"tokyo": (0, 0), "london": (8, 0), "newyork": (13, 30), "utc": (0, 0)}
    if session_key in anchors:
        h, m = anchors[session_key]
        cand = now_utc.replace(hour=h, minute=m, second=0, microsecond=0)
        if cand > now_utc:
            cand -= dt.timedelta(days=1)
        return cand
    # Auto: pick the most recent major session open (00:00 Tokyo, 08:00 London, 13:30 NY)
    cands = []
    for d_off in (0, -1):
        base = (now_utc + dt.timedelta(days=d_off)).replace(second=0, microsecond=0)
        for name, (h, m) in (("tokyo", (0, 0)), ("london", (8, 0)), ("newyork", (13, 30))):
            t = base.replace(hour=h, minute=m)
            if t <= now_utc:
                cands.append((t, name))
    cands.sort(key=lambda x: x[0])
    return cands[-1][0] if cands else now_utc.replace(hour=0, minute=0, second=0, microsecond=0)


# ---------------------------------------------------------------- Yahoo Data Fetching + Cache

def _fetch_url(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, application/xml"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def fetch_yahoo_chart(yahoo_sym, rng="5d", interval="5m", ttl_sec=10):
    """Fetch Yahoo v8 chart JSON with optional short disk cache & fallback."""
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", yahoo_sym)
    cache_path = os.path.join(CACHE_DIR, f"yf_{safe}_{rng}_{interval}.json")
    now_ts = time.time()
    if ttl_sec > 0 and os.path.isfile(cache_path) and (now_ts - os.path.getmtime(cache_path)) < ttl_sec:
        try:
            with open(cache_path, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            pass

    last_err = None
    extra = "&includePrePost=true" if interval in ("1m", "5m", "15m") else ""
    for host in ("query2", "query1"):
        url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(yahoo_sym)}?range={rng}&interval={interval}{extra}"
        try:
            data = json.loads(_fetch_url(url, timeout=8))
            res = (data.get("chart") or {}).get("result")
            if res:
                with open(cache_path, "w", encoding="utf-8") as fh:
                    json.dump(data, fh)
                return data
        except Exception as exc:
            last_err = str(exc)

    if os.path.isfile(cache_path):
        try:
            with open(cache_path, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            pass
    raise RuntimeError(f"Yahoo fetch failed for {yahoo_sym}: {last_err}")


def parse_bars(chart_json, inst):
    res = ((chart_json or {}).get("chart") or {}).get("result") or []
    if not res:
        raise RuntimeError(f"No chart result for {inst['symbol']}")
    r = res[0]
    meta = r.get("meta") or {}
    q = ((r.get("indicators") or {}).get("quote") or [{}])[0] or {}
    ts_list = r.get("timestamp") or []

    def at(k, i):
        arr = q.get(k) or []
        return arr[i] if i < len(arr) else None

    bars = []
    for i, t in enumerate(ts_list):
        c = at("close", i)
        if t is None or c is None:
            continue
        o, h, lo = at("open", i), at("high", i), at("low", i)
        bars.append({
            "ts": int(t),
            "dt": dt.datetime.fromtimestamp(int(t), dt.timezone.utc),
            "o": float(c if o is None else o),
            "h": float(c if h is None else h),
            "l": float(c if lo is None else lo),
            "c": float(c),
            "v": int(at("volume", i) or 0),
        })
    prev_close = meta.get("previousClose") or meta.get("chartPreviousClose")
    live_price = meta.get("regularMarketPrice") or (bars[-1]["c"] if bars else None)
    return {
        "symbol": inst["symbol"],
        "yahoo": inst["yahoo"],
        "price": r_inst(live_price, inst) if live_price is not None else None,
        "prev_close": r_inst(prev_close, inst) if prev_close is not None else None,
        "data_time": meta.get("regularMarketTime"),
        "bars": bars,
    }


def fetch_realtime_quotes():
    """Fetch zero-cache real-time prices directly from TradingView Scanner API for all 15 pairs."""
    now_utc = dt.datetime.now(dt.timezone.utc)
    prices_doc = read_json("prices.json") or {"prices": {}}
    by_tv = {i["tv"]: i for i in INSTRUMENTS}
    out_map = {}

    try:
        payload = {
            "symbols": {"tickers": [i["tv"] for i in INSTRUMENTS], "query": {"types": []}},
            "columns": ["name", "close", "change", "bid", "ask", "high", "low"],
        }
        req = urllib.request.Request(
            "https://scanner.tradingview.com/global/scan",
            data=json.dumps(payload).encode("utf-8"),
            headers={"User-Agent": UA, "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            tv_data = json.loads(resp.read().decode("utf-8", "replace"))
        for row in tv_data.get("data") or []:
            inst = by_tv.get(row.get("s"))
            if not inst:
                continue
            cols = row.get("d") or []
            close_px = cols[1] if len(cols) > 1 else None
            chg_pct = cols[2] if len(cols) > 2 else None
            bid_px = cols[3] if len(cols) > 3 else None
            ask_px = cols[4] if len(cols) > 4 else None
            # Use bid/live close matching TradingView spot feed
            px = bid_px if (bid_px is not None and inst["category"] in ("Metals", "Major FX", "Cross FX", "Indices")) else close_px
            if px is None:
                px = close_px
            if px is None:
                continue
            sym = inst["symbol"]
            px_r = r_inst(px, inst)
            out_map[sym] = {
                "symbol": sym,
                "price": px_r,
                "bid": r_inst(bid_px, inst) if bid_px is not None else px_r,
                "ask": r_inst(ask_px, inst) if ask_px is not None else px_r,
                "chg_pct": round(float(chg_pct), 2) if chg_pct is not None else None,
                "source": "TradingView",
            }
            prices_doc["prices"][sym] = px_r
    except Exception:
        pass

    # Fallback for any missing symbol
    missing = [i for i in INSTRUMENTS if i["symbol"] not in out_map]
    if missing:
        def quote_fallback(inst):
            sym = inst["symbol"]
            px, prev = None, None
            try:
                raw = fetch_yahoo_chart(inst["yahoo"], rng="1d", interval="1m", ttl_sec=0)
                parsed = parse_bars(raw, inst)
                px, prev = parsed["price"], parsed["prev_close"]
            except Exception:
                pass
            if px is None:
                return None
            px_r = r_inst(px, inst)
            chg = round(((px_r / prev) - 1.0) * 100.0, 2) if prev else None
            return {"symbol": sym, "price": px_r, "chg_pct": chg, "source": "Yahoo-1m"}

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            for q in pool.map(quote_fallback, missing):
                if q:
                    out_map[q["symbol"]] = q
                    prices_doc["prices"][q["symbol"]] = q["price"]

    prices_doc["as_of"] = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    prices_doc["ist"] = fmt_ist(now_utc)
    write_json("prices.json", prices_doc)
    return {"as_of": prices_doc["as_of"], "ist": prices_doc["ist"], "quotes": out_map}


def calculate_lot_size(symbol="XAUUSD", balance=10000.0, risk_pct=1.0, risk_usd=None, entry=None, stop=None, target=None, leverage=100.0):
    """Universal position & lot-size calculator across Indices, Metals, Crypto & FX."""
    inst = get_inst(symbol)
    sym = inst["symbol"]
    prices_doc = read_json("prices.json") or {"prices": {}}
    entry_px = float(entry) if entry else float(prices_doc.get("prices", {}).get(sym) or 0)
    if entry_px <= 0:
        q = fetch_realtime_quotes()["quotes"].get(sym)
        entry_px = float(q["price"]) if q else 1.0

    bal = float(balance or 10000.0)
    lev = max(1.0, float(leverage or 100.0))
    risk_amt = float(risk_usd) if (risk_usd is not None and float(risk_usd) > 0) else round(bal * float(risk_pct or 1.0) / 100.0, 2)
    stop_px = float(stop) if stop else r_inst(entry_px * 0.995, inst)
    stop_dist = abs(entry_px - stop_px)
    if stop_dist <= 0:
        stop_dist = inst["pip"] * 10.0
    stop_pips = round(stop_dist / inst["pip"], 1)

    # USD pip value per 1.00 Standard Lot
    lot_units = float(inst["lot_units"])
    usdjpy_px = float(prices_doc.get("prices", {}).get("USDJPY") or 161.5)
    if sym.endswith("USD") and inst["category"] in ("Major FX", "Cross FX", "Metals", "Crypto", "Indices"):
        # Direct USD-quoted: 1 pip movement per standard lot = pip * lot_units
        pip_val_per_lot = inst["pip"] * lot_units
        notional_per_lot = entry_px * lot_units
    elif sym.startswith("USD"):
        # USD-base (USDJPY, USDCHF, USDCAD): convert quote currency pip into USD
        pip_val_per_lot = (inst["pip"] / entry_px) * lot_units
        notional_per_lot = lot_units
    elif sym.endswith("JPY"):
        # Cross JPY (EURJPY, GBPJPY): convert JPY pip to USD via USDJPY
        pip_val_per_lot = (inst["pip"] / usdjpy_px) * lot_units
        notional_per_lot = (entry_px / usdjpy_px) * lot_units
    elif sym == "EURGBP":
        gbpusd_px = float(prices_doc.get("prices", {}).get("GBPUSD") or 1.28)
        pip_val_per_lot = (inst["pip"] * gbpusd_px) * lot_units
        notional_per_lot = entry_px * gbpusd_px * lot_units
    else:
        pip_val_per_lot = inst["pip"] * lot_units
        notional_per_lot = entry_px * lot_units

    std_lots = risk_amt / (stop_pips * pip_val_per_lot) if (stop_pips > 0 and pip_val_per_lot > 0) else 0.0
    std_lots = round(max(0.0, std_lots), 3)
    units = round(std_lots * lot_units, 3 if inst["category"] == "Crypto" else 2)
    notional_usd = round(std_lots * notional_per_lot, 2)
    margin_usd = round(notional_usd / lev, 2)

    rr = None
    reward_usd = None
    if target is not None and float(target) > 0:
        tgt_dist = abs(float(target) - entry_px)
        rr = round(tgt_dist / stop_dist, 2) if stop_dist > 0 else None
        reward_usd = round(risk_amt * rr, 2) if rr is not None else None

    return {
        "symbol": sym,
        "category": inst["category"],
        "decimals": inst["decimals"],
        "unit": inst["unit"],
        "entry": r_inst(entry_px, inst),
        "stop": r_inst(stop_px, inst),
        "stop_pips": stop_pips,
        "risk_usd": round(risk_amt, 2),
        "risk_pct": round(risk_amt / bal * 100.0, 2) if bal > 0 else 0.0,
        "std_lots": std_lots,
        "mini_lots": round(std_lots * 10.0, 2),
        "micro_lots": round(std_lots * 100.0, 1),
        "units": units,
        "pip_value_per_lot": round(pip_val_per_lot, 2),
        "notional_usd": notional_usd,
        "margin_usd": margin_usd,
        "leverage": lev,
        "rr": rr,
        "reward_usd": reward_usd,
    }


def compute_rsi14(closes):
    if len(closes) < 15:
        return None
    gains, losses = [], []
    for i in range(1, 15):
        d = closes[i] - closes[i - 1]
        gains.append(max(0.0, d))
        losses.append(max(0.0, -d))
    ag = sum(gains) / 14.0
    al = sum(losses) / 14.0
    for i in range(15, len(closes)):
        d = closes[i] - closes[i - 1]
        ag = (ag * 13.0 + max(0.0, d)) / 14.0
        al = (al * 13.0 + max(0.0, -d)) / 14.0
    if al == 0:
        return 100.0
    rs = ag / al
    return round(100.0 - 100.0 / (1.0 + rs), 1)


# ---------------------------------------------------------------- Skill 1: Watchlist & Scanner

def scan_all_instruments(session="auto", or_minutes=15):
    now_utc = dt.datetime.now(dt.timezone.utc)
    sess_start = resolve_session_start(session, now_utc)
    or_end = sess_start + dt.timedelta(minutes=or_minutes)

    def scan_one(inst):
        try:
            raw = fetch_yahoo_chart(inst["yahoo"], rng="5d", interval="5m", ttl_sec=45)
            parsed = parse_bars(raw, inst)
            bars = parsed["bars"]
            if not bars:
                return None
            price = parsed["price"]
            prev = parsed["prev_close"] or bars[0]["c"]
            chg_pct = round(((price / prev) - 1.0) * 100.0, 2) if prev else 0.0
            closes = [b["c"] for b in bars[-40:]]
            rsi = compute_rsi14(closes)
            ma20 = sum(closes[-20:]) / 20.0 if len(closes) >= 20 else None

            # Session ORB
            sess_bars = [b for b in bars if b["dt"] >= sess_start and b["ts"] % 300 == 0]
            or_bars = [b for b in sess_bars if b["dt"] < or_end]
            post_bars = [b for b in sess_bars if b["dt"] >= or_end]
            or_high = max(b["h"] for b in or_bars) if or_bars else None
            or_low = min(b["l"] for b in or_bars) if or_bars else None

            setups = []
            direction = None
            trig_time = None
            pct_over = None
            if or_high is not None and or_low is not None and post_bars:
                for b in post_bars:
                    if b["c"] > or_high:
                        setups.append("ORB Long")
                        direction = "buy"
                        trig_time = fmt_ist(b["dt"] + dt.timedelta(minutes=5), with_date=False)
                        pct_over = round(((b["c"] / or_high) - 1.0) * 100.0, 3)
                        break
                    if b["c"] < or_low:
                        setups.append("ORB Short")
                        direction = "sell"
                        trig_time = fmt_ist(b["dt"] + dt.timedelta(minutes=5), with_date=False)
                        pct_over = round(((or_low / b["c"]) - 1.0) * 100.0, 3)
                        break

            if len(closes) >= 21:
                hi20 = max(closes[-21:-1])
                lo20 = min(closes[-21:-1])
                if closes[-1] > hi20:
                    setups.append("20-Bar High")
                elif closes[-1] < lo20:
                    setups.append("20-Bar Low")
            if ma20 and len(closes) >= 2 and closes[-2] < ma20 <= closes[-1]:
                setups.append("MA20 Reclaim")
            if rsi is not None:
                if rsi < 30:
                    setups.append("RSI Oversold")
                elif rsi > 70:
                    setups.append("RSI Overbought")

            return {
                "symbol": inst["symbol"],
                "name": inst["name"],
                "category": inst["category"],
                "decimals": inst["decimals"],
                "price": price,
                "prev_close": prev,
                "chg_pct": chg_pct,
                "rsi": rsi,
                "or_high": r_inst(or_high, inst) if or_high is not None else None,
                "or_low": r_inst(or_low, inst) if or_low is not None else None,
                "direction": direction,
                "trig_time": trig_time,
                "pct_over": pct_over,
                "setups": setups,
            }
        except Exception as exc:
            return {"symbol": inst["symbol"], "name": inst["name"], "category": inst["category"], "decimals": inst["decimals"], "error": str(exc), "setups": []}

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(scan_one, INSTRUMENTS))
    rows = [r for r in rows if r]
    # Overlay TradingView real-time quotes onto scanner rows so prices match TradingView
    try:
        tv_q = fetch_realtime_quotes().get("quotes") or {}
        for r in rows:
            q = tv_q.get(r["symbol"])
            if q and q.get("price") is not None:
                r["price"] = q["price"]
                if q.get("chg_pct") is not None:
                    r["chg_pct"] = q["chg_pct"]
    except Exception:
        pass
    hits = [r for r in rows if r.get("setups")]
    doc = {
        "created_by": "fx-scanner",
        "as_of": fmt_ist(now_utc),
        "session_start": fmt_ist(sess_start),
        "session": session,
        "or_minutes": or_minutes,
        "universe": len(INSTRUMENTS),
        "scanned": len([r for r in rows if not r.get("error")]),
        "rows": rows,
        "hits": hits,
    }
    write_json("watchlist.json", doc)
    return doc


# ---------------------------------------------------------------- Skill 2: Entry Timer

def check_entry(symbol, session="auto", setup="orb", interval="5m", or_minutes=15, level=None, side="auto", write=True):
    inst = get_inst(symbol)
    step = 60 if interval == "1m" else (900 if interval == "15m" else 300)
    rng = "1d" if interval == "1m" else "5d"
    raw = fetch_yahoo_chart(inst["yahoo"], rng=rng, interval=interval, ttl_sec=30)
    parsed = parse_bars(raw, inst)
    now_utc = dt.datetime.now(dt.timezone.utc)
    sess_start = resolve_session_start(session, now_utc)
    or_end = sess_start + dt.timedelta(minutes=or_minutes)

    # Keep bars for the chart (last ~48 bars including session)
    grid_bars = [b for b in parsed["bars"] if b["ts"] % step == 0]
    sess_bars = [b for b in grid_bars if b["dt"] >= sess_start]
    chart_bars = grid_bars[-54:] if len(grid_bars) > 54 else grid_bars

    or_bars = [b for b in sess_bars if b["dt"] < or_end]
    or_high = r_inst(max(b["h"] for b in or_bars), inst) if or_bars else None
    or_low = r_inst(min(b["l"] for b in or_bars), inst) if or_bars else None

    closed_bars = [b for b in sess_bars if (b["dt"] + dt.timedelta(seconds=step)) <= now_utc]
    post_bars = [b for b in closed_bars if b["dt"] >= or_end] if setup == "orb" else closed_bars

    status = "waiting"
    trig = None
    chosen_side = side if side in ("buy", "sell") else "buy"
    reason = "Waiting for a completed bar to close outside the opening range."

    if setup == "level" and level is not None:
        lvl = float(level)
        for idx, b in enumerate(post_bars):
            if chosen_side == "buy" and b["c"] > lvl:
                status, trig = "triggered", (b, idx, lvl, "buy")
                break
            if chosen_side == "sell" and b["c"] < lvl:
                status, trig = "triggered", (b, idx, lvl, "sell")
                break
    elif or_high is not None and or_low is not None:
        if now_utc < or_end:
            reason = f"Opening range forming ({len(or_bars)} bars); completes at {or_end.strftime('%H:%M UTC')}."
        else:
            for idx, b in enumerate(post_bars):
                if side in ("auto", "buy") and b["c"] > or_high:
                    status, trig = "triggered", (b, idx, or_high, "buy")
                    break
                if side in ("auto", "sell") and b["c"] < or_low:
                    status, trig = "triggered", (b, idx, or_low, "sell")
                    break
            if status == "waiting" and closed_bars:
                last_c = r_inst(closed_bars[-1]["c"], inst)
                d_hi = round((or_high - last_c) / inst["pip"], 1)
                d_lo = round((last_c - or_low) / inst["pip"], 1)
                reason = f"Last close {last_c}: {d_hi} pips below OR High, {d_lo} pips above OR Low."
    else:
        status = "no-data"
        reason = "No bars returned for this session yet."

    if trig:
        tb, idx, lvl, tside = trig
        t_close = fmt_ist(tb["dt"] + dt.timedelta(seconds=step), with_date=False)
        t_price = r_inst(tb["c"], inst)
        chosen_side = tside
        direction_word = "above OR High" if tside == "buy" else "below OR Low"
        reason = f"{fmt_ist(tb['dt'], with_date=False)} bar closed {direction_word} ({r_inst(lvl, inst)}) at {t_price}."
    else:
        t_close = fmt_ist(closed_bars[-1]["dt"], with_date=False) if closed_bars else None
        t_price = r_inst(closed_bars[-1]["c"], inst) if closed_bars else parsed["price"]

    doc = {
        "created_by": "fx-entry",
        "symbol": inst["symbol"],
        "name": inst["name"],
        "decimals": inst["decimals"],
        "pip": inst["pip"],
        "setup": setup,
        "side": chosen_side,
        "date": sess_start.astimezone(IST_TZ).strftime("%Y-%m-%d"),
        "session_start": fmt_ist(sess_start, with_date=False),
        "status": status,
        "time": t_close,
        "price": t_price,
        "live_price": parsed["price"],
        "prev_close": parsed["prev_close"],
        "interval": interval,
        "opening_range": {"high": or_high, "low": or_low, "minutes": or_minutes} if or_high is not None else None,
        "reason": reason,
        "bars": [
            {
                "t": b["dt"].astimezone(IST_TZ).strftime("%H:%M"),
                "o": r_inst(b["o"], inst),
                "h": r_inst(b["h"], inst),
                "l": r_inst(b["l"], inst),
                "c": r_inst(b["c"], inst),
                "v": b["v"],
                "in_or": sess_start <= b["dt"] < or_end,
            }
            for b in chart_bars
        ],
    }
    if write:
        write_json("entry.json", doc)
    return doc


# ---------------------------------------------------------------- Skill 3: Exit Planner

def plan_exit(symbol=None, side=None, stop_rule="or-mid", target_rule="1.5R", entry_override=None, write=True):
    entry_doc = read_json("entry.json") or {}
    sym = (symbol or entry_doc.get("symbol") or "XAUUSD").upper()
    inst = get_inst(sym)
    if entry_doc.get("symbol") != sym:
        entry_doc = check_entry(sym, write=True)

    chosen_side = (side or entry_doc.get("side") or "buy").lower()
    if chosen_side not in ("buy", "sell"):
        chosen_side = "buy"

    entry_price = float(entry_override) if entry_override else float(entry_doc.get("price") or entry_doc.get("live_price") or 0)
    if entry_price <= 0:
        raise ValueError(f"No valid entry price for {sym}")

    orr = entry_doc.get("opening_range") or {}
    or_h, or_l = orr.get("high"), orr.get("low")

    # Compute ATR14 from bars if needed
    bars = entry_doc.get("bars") or []
    trs = []
    for i in range(1, len(bars)):
        h, l, pc = bars[i]["h"], bars[i]["l"], bars[i - 1]["c"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    atr14 = (sum(trs[-14:]) / len(trs[-14:])) if trs else entry_price * 0.002

    sr = str(stop_rule or "or-mid").lower()
    if sr == "or-mid" and or_h is not None and or_l is not None:
        raw_stop = (or_h + or_l) / 2.0
        stop_label = f"Range Mid ({r_inst(or_h, inst)}–{r_inst(or_l, inst)})"
    elif sr in ("or-low", "or-edge"):
        if chosen_side == "buy" and or_l is not None:
            raw_stop = or_l
            stop_label = "Range Low"
        elif chosen_side == "sell" and or_h is not None:
            raw_stop = or_h
            stop_label = "Range High"
        else:
            raw_stop = entry_price - atr14 if chosen_side == "buy" else entry_price + atr14
            stop_label = "1x ATR fallback"
    elif sr.startswith("atr:"):
        mult = float(sr.split(":", 1)[1])
        raw_stop = entry_price - mult * atr14 if chosen_side == "buy" else entry_price + mult * atr14
        stop_label = f"{mult}x ATR(14)"
    elif sr.startswith("pct:"):
        pct = float(sr.split(":", 1)[1]) / 100.0
        raw_stop = entry_price * (1.0 - pct) if chosen_side == "buy" else entry_price * (1.0 + pct)
        stop_label = f"{pct*100:.2f}% stop"
    elif sr.startswith("price:"):
        raw_stop = float(sr.split(":", 1)[1])
        stop_label = "Custom stop"
    else:
        raw_stop = entry_price - atr14 * 1.5 if chosen_side == "buy" else entry_price + atr14 * 1.5
        stop_label = "1.5x ATR(14)"

    stop = r_inst(raw_stop, inst)
    if chosen_side == "buy" and stop >= entry_price:
        stop = r_inst(entry_price - atr14, inst)
        stop_label += " (adjusted below entry)"
    elif chosen_side == "sell" and stop <= entry_price:
        stop = r_inst(entry_price + atr14, inst)
        stop_label += " (adjusted above entry)"

    risk = abs(entry_price - stop)
    if risk <= 0:
        raise ValueError("Stop equals entry price")

    tr = str(target_rule or "1.5R").upper()
    if tr.startswith("PRICE:"):
        target = r_inst(float(tr.split(":", 1)[1]), inst)
        rr = round(abs(target - entry_price) / risk, 2)
        target_label = f"Custom target ({rr}R)"
    else:
        r_mult = float(tr.rstrip("R"))
        target = r_inst(entry_price + r_mult * risk if chosen_side == "buy" else entry_price - r_mult * risk, inst)
        rr = round(r_mult, 2)
        target_label = f"{rr}R"

    risk_pips = round(risk / inst["pip"], 1)
    plan = {
        "created_by": "fx-exit",
        "symbol": inst["symbol"],
        "name": inst["name"],
        "decimals": inst["decimals"],
        "pip": inst["pip"],
        "side": chosen_side,
        "date": entry_doc.get("date") or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
        "setup": entry_doc.get("setup") or "orb",
        "entry": r_inst(entry_price, inst),
        "entry_time": entry_doc.get("time") or dt.datetime.now(dt.timezone.utc).strftime("%H:%M UTC"),
        "opening_range": orr or None,
        "stop": stop,
        "stop_rule": sr,
        "stop_label": stop_label,
        "target": target,
        "target_r": rr,
        "target_label": target_label,
        "risk_per_unit": round(risk, inst["decimals"] + 1),
        "risk_pips": risk_pips,
        "reward_risk": rr,
        "flat_by": "21:55 UTC" if not inst["mode_247"] else "23:55 UTC",
        "created_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if write:
        write_json("plan.json", plan)
    return plan


# ---------------------------------------------------------------- Skill 4: Time Machine (60d 5m Monte Carlo)

def run_timemachine(symbol=None, replays=5000, seed=19, horizon_bars=72, write=True):
    plan = read_json("plan.json") or {}
    sym = (symbol or plan.get("symbol") or "XAUUSD").upper()
    inst = get_inst(sym)
    if plan.get("symbol") != sym:
        plan = plan_exit(sym, write=True)

    raw = fetch_yahoo_chart(inst["yahoo"], rng="60d", interval="5m", ttl_sec=300)
    parsed = parse_bars(raw, inst)
    bars = [b for b in parsed["bars"] if b["ts"] % 300 == 0]
    if len(bars) < 200:
        raise RuntimeError(f"Insufficient 5m history for {sym} ({len(bars)} bars)")

    # Build relative 5m bar multipliers grouped by UTC hour-of-day (bucket 0..23)
    buckets = {h: [] for h in range(24)}
    for i in range(1, len(bars)):
        prev_c = bars[i - 1]["c"]
        if prev_c <= 0:
            continue
        b = bars[i]
        # Skip huge weekend gaps (>20 min)
        if b["ts"] - bars[i - 1]["ts"] > 1200:
            continue
        buckets[b["dt"].hour].append((b["h"] / prev_c, b["l"] / prev_c, b["c"] / prev_c))

    all_moves = [m for lst in buckets.values() for m in lst]
    if len(all_moves) < 100:
        raise RuntimeError(f"Insufficient continuous 5m steps for {sym}")

    rng = random.Random(int(seed))
    entry = float(plan["entry"])
    stop = float(plan["stop"])
    target = float(plan["target"])
    side = plan.get("side", "buy")
    risk = abs(entry - stop)
    rr = float(plan.get("reward_risk") or 1.0)
    now_h = dt.datetime.now(dt.timezone.utc).hour

    t_first, s_first, neither, green = 0, 0, 0, 0
    r_sum = 0.0
    closes = []
    # Collect paths for fan bands (subsample up to 1500 paths)
    band_cap = min(int(replays), 1500)
    path_matrix = [[] for _ in range(horizon_bars + 1)]

    for i in range(int(replays)):
        px = entry
        hit = None
        if i < band_cap:
            path_matrix[0].append(px)
        for step_idx in range(1, horizon_bars + 1):
            h_bucket = (now_h + (step_idx * 5) // 60) % 24
            pool = buckets.get(h_bucket) or all_moves
            rh, rl, rc = pool[rng.randrange(len(pool))]
            hi = px * rh
            lo = px * rl
            px = px * rc
            if i < band_cap:
                path_matrix[step_idx].append(px)
            if hit is None:
                if side == "buy":
                    if lo <= stop:
                        hit = "stop"
                    elif hi >= target:
                        hit = "target"
                else:
                    if hi >= stop:
                        hit = "stop"
                    elif lo <= target:
                        hit = "target"
        closes.append(px)
        if hit == "target":
            t_first += 1
            green += 1
            r_sum += rr
        elif hit == "stop":
            s_first += 1
            r_sum -= 1.0
        else:
            neither += 1
            if (side == "buy" and px > entry) or (side == "sell" and px < entry):
                green += 1
            pnl_r = ((px - entry) / risk) if side == "buy" else ((entry - px) / risk)
            r_sum += pnl_r

    closes.sort()
    n = len(closes)
    p5_c = r_inst(closes[int(0.05 * n)], inst)
    med_c = r_inst(closes[int(0.50 * n)], inst)
    p95_c = r_inst(closes[int(0.95 * n)], inst)

    bands = []
    for col in path_matrix:
        col.sort()
        m = len(col)
        bands.append([
            r_inst(col[int(0.05 * m)], inst),
            r_inst(col[int(0.25 * m)], inst),
            r_inst(col[int(0.50 * m)], inst),
            r_inst(col[int(0.75 * m)], inst),
            r_inst(col[int(0.95 * m)], inst),
        ])

    lo_h, hi_h = closes[0], closes[-1]
    span_h = max(inst["pip"], hi_h - lo_h)
    bins = [0] * 24
    for c in closes:
        idx = min(23, max(0, int((c - lo_h) / span_h * 24)))
        bins[idx] += 1

    # Historical daily session replay on last ~45 days
    by_day = {}
    for b in bars:
        by_day.setdefault(b["dt"].strftime("%Y-%m-%d"), []).append(b)
    hist_trig, hist_t, hist_s, hist_n, hist_r = 0, 0, 0, 0, 0.0
    for day_str, dbars in sorted(by_day.items())[-45:]:
        if len(dbars) < 20:
            continue
        anchor_bars = [x for x in dbars if x["dt"].hour == 8] or dbars[:12]
        if len(anchor_bars) < 3:
            continue
        orb = anchor_bars[:3]
        oh, ol = max(x["h"] for x in orb), min(x["l"] for x in orb)
        after = [x for x in dbars if x["dt"] > orb[-1]["dt"]][:horizon_bars]
        e_px, e_side, e_idx = None, None, None
        for k, x in enumerate(after):
            if side == "buy" and x["c"] > oh:
                e_px, e_side, e_idx = x["c"], "buy", k
                break
            if side == "sell" and x["c"] < ol:
                e_px, e_side, e_idx = x["c"], "sell", k
                break
        if e_px is None:
            continue
        hist_trig += 1
        d_stop = (oh + ol) / 2.0
        d_risk = abs(e_px - d_stop)
        if d_risk <= 0:
            continue
        d_tgt = e_px + rr * d_risk if e_side == "buy" else e_px - rr * d_risk
        outcome = None
        for x in after[e_idx + 1:]:
            if e_side == "buy":
                if x["l"] <= d_stop:
                    outcome = "stop"; break
                if x["h"] >= d_tgt:
                    outcome = "target"; break
            else:
                if x["h"] >= d_stop:
                    outcome = "stop"; break
                if x["l"] <= d_tgt:
                    outcome = "target"; break
        if outcome == "target":
            hist_t += 1; hist_r += rr
        elif outcome == "stop":
            hist_s += 1; hist_r -= 1.0
        else:
            hist_n += 1
            lc = after[-1]["c"]
            hist_r += ((lc - e_px) / d_risk) if e_side == "buy" else ((e_px - lc) / d_risk)

    p_t = t_first / n
    p_s = s_first / n
    decided = p_t + p_s
    win_decided = (p_t / decided) if decided > 0 else 0.5
    breakeven = 1.0 / (1.0 + rr)
    diff_pts = (win_decided - breakeven) * 100.0
    if abs(diff_pts) < 5.0:
        verdict = f"Close to break-even ({rr:.1f}R): target first {p_t*100:.1f}% vs stop first {p_s*100:.1f}%."
    elif diff_pts >= 15.0:
        verdict = f"Strongly leans toward target: {p_t*100:.1f}% vs stop {p_s*100:.1f}% ({diff_pts:+.1f} pts vs break-even)."
    elif diff_pts > 0:
        verdict = f"Leans toward target: {p_t*100:.1f}% vs stop {p_s*100:.1f}% ({diff_pts:+.1f} pts vs break-even)."
    elif diff_pts <= -15.0:
        verdict = f"Strongly leans toward stop: stop {p_s*100:.1f}% vs target {p_t*100:.1f}% ({diff_pts:.1f} pts vs break-even)."
    else:
        verdict = f"Leans toward stop: stop {p_s*100:.1f}% vs target {p_t*100:.1f}% ({diff_pts:.1f} pts vs break-even)."

    doc = {
        "created_by": "fx-timemachine",
        "created_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "plan": plan,
        "mc": {
            "replays": int(replays),
            "seed": int(seed),
            "horizon_bars": horizon_bars,
            "p_target": round(p_t, 4),
            "p_stop": round(p_s, 4),
            "p_neither": round(neither / n, 4),
            "p_green": round(green / n, 4),
            "median_close": med_c,
            "p5_close": p5_c,
            "p95_close": p95_c,
            "avg_R": round(r_sum / n, 3),
            "bands": bands,
            "hist": {"lo": r_inst(lo_h, inst), "hi": r_inst(hi_h, inst), "bins": bins},
        },
        "history": {
            "sessions": len(by_day),
            "triggered": hist_trig,
            "target": hist_t,
            "stop": hist_s,
            "close": hist_n,
            "avg_R": round(hist_r / hist_trig, 3) if hist_trig else 0.0,
        },
        "verdict": verdict,
    }
    if write:
        write_json("timemachine.json", doc)
    return doc


# ---------------------------------------------------------------- Skill 5: Position Sizing (Budget & Lots)

def size_trade(order_type="market", write=True):
    plan = read_json("plan.json")
    if not plan:
        raise ValueError("No trader/plan.json yet. Build an Exit Plan first.")
    cfg = read_json("config.json") or DEFAULT_FX_CONFIG
    portfolio = read_json("portfolio.json") or {"cash": float(cfg.get("budget", 10000)), "positions": []}
    inst = get_inst(plan["symbol"])

    budget = float(cfg.get("budget", 10000))
    buf_pct = float(cfg.get("cash_buffer_pct", 10))
    cash_avail = min(budget * (1.0 - buf_pct / 100.0), float(portfolio.get("cash", budget)))
    max_loss = float(cfg.get("max_loss_per_trade_usd", 100))
    max_pos_usd = budget * float(cfg.get("max_position_pct", 50)) / 100.0
    max_order_usd = float(cfg.get("max_order_usd", 8000))
    min_order_usd = float(cfg.get("min_order_usd", 10))

    entry = float(plan["entry"])
    risk_unit = float(plan["risk_per_unit"])
    # Value per 1 unit in USD (for USDJPY/USDCAD/USDCHF convert notional roughly to USD)
    sym = inst["symbol"]
    usd_per_unit = 1.0 if sym.startswith("USD") else entry
    risk_usd_per_unit = risk_unit if not sym.startswith("USD") else (risk_unit / entry)

    def round_units(u):
        if inst["category"] in ("Major FX", "Cross FX"):
            # Round down to micro-lots (1,000 units = 0.01 lot)
            return max(0, int(u // 1000) * 1000)
        if inst["category"] == "Crypto":
            return round(math.floor(u * 1000) / 1000.0, 3)
        return round(math.floor(u * 100) / 100.0, 2)

    raw_limits = [
        ("Max Loss",     max_loss / risk_usd_per_unit if risk_usd_per_unit > 0 else 0, f"${max_loss:.0f} / ${risk_usd_per_unit:.4f} risk"),
        ("Position Cap", max_pos_usd / usd_per_unit,  f"{cfg.get('max_position_pct',50)}% of ${budget:,.0f}"),
        ("Max Order",    max_order_usd / usd_per_unit, f"${max_order_usd:,.0f} order cap"),
        ("Cash Buffer",  cash_avail / usd_per_unit,    f"${cash_avail:,.0f} available cash"),
    ]
    sized = [(name, round_units(u), how) for name, u, how in raw_limits]
    binding = min(sized, key=lambda x: x[1])
    qty = binding[1]
    notional = round(qty * usd_per_unit, 2)
    est_loss = round(qty * risk_usd_per_unit, 2)
    lots = round(qty / inst["lot_units"], 3)

    refusal = None
    if qty <= 0 or notional < min_order_usd:
        refusal = f"Size {qty} ({notional:.2f} USD) below minimum order ${min_order_usd}."
    elif float(plan["reward_risk"]) < float(cfg.get("min_reward_risk", 1.0)):
        refusal = f"Reward:risk {plan['reward_risk']} below minimum {cfg.get('min_reward_risk', 1.0)}."

    limits_out = [
        {"name": n, "qty": q, "lots": round(q / inst["lot_units"], 3), "how": h, "binds": (n == binding[0])}
        for n, q, h in sized
    ]
    order = None
    if not refusal:
        order = {
            "symbol": sym,
            "side": plan["side"],
            "qty": str(qty),
            "lots": lots,
            "unit": inst["unit"],
            "type": order_type,
            "time_in_force": "gtc",
            "order_class": "bracket",
            "take_profit_limit_price": str(plan["target"]),
            "stop_loss_stop_price": str(plan["stop"]),
            "why": f"{sym} {plan['side'].upper()}: {qty} {inst['unit']} ({lots} lots), bound by {binding[0]} (${est_loss:.2f} risk)",
            "plan": {
                "entry": entry,
                "stop": plan["stop"],
                "target": plan["target"],
                "risk_per_unit": risk_unit,
                "risk_pips": plan["risk_pips"],
                "max_loss": est_loss,
                "notional_usd": notional,
                "reward_risk": plan["reward_risk"],
                "setup": plan["setup"],
                "flat_by": plan["flat_by"],
            },
        }

    orders_doc = {
        "created_by": "fx-budget",
        "created_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "paper": True,
        "sizing": {
            "symbol": sym,
            "side": plan["side"],
            "qty": qty,
            "lots": lots,
            "unit": inst["unit"],
            "notional_usd": notional,
            "max_loss": est_loss,
            "bound_by": binding[0],
            "limits": limits_out,
            "refusal": refusal,
        },
        "orders": [order] if order else [],
    }
    if write:
        write_json("orders.json", orders_doc)
    return orders_doc


# ---------------------------------------------------------------- Skill 6: Risk Guard

def order_fingerprint(order):
    core = {k: order.get(k) for k in ("symbol", "side", "qty", "type", "take_profit_limit_price", "stop_loss_stop_price")}
    return hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()[:16]


def check_risk(write=True):
    orders_doc = read_json("orders.json") or {}
    orders = orders_doc.get("orders") or []
    if not orders:
        raise ValueError("No proposed orders in trader/orders.json.")
    cfg = read_json("config.json") or DEFAULT_FX_CONFIG
    portfolio = read_json("portfolio.json") or {"cash": float(cfg.get("budget", 10000)), "positions": []}
    broker = read_json(os.path.join("state", "broker.json")) or {"orders": []}
    now_utc = dt.datetime.now(dt.timezone.utc)
    today_str = now_utc.strftime("%Y-%m-%d")
    clocks = global_sessions(now_utc)

    today_placed = [o for o in broker.get("orders", []) if o.get("date") == today_str and o.get("status") == "placed"]
    entries_today = sum(1 for o in today_placed if o.get("kind") == "entry")
    loss_today = sum(float(o.get("max_loss") or 0) for o in today_placed if o.get("kind") == "entry")

    results = []
    passed_cnt, blocked_cnt = 0, 0
    cash = float(portfolio.get("cash", cfg.get("budget", 10000)))

    for idx, ord_item in enumerate(orders, 1):
        sym = ord_item["symbol"]
        inst = get_inst(sym)
        side = ord_item["side"]
        plan_info = ord_item.get("plan") or {}
        is_exit = (ord_item.get("kind") == "exit") or any(
            p["symbol"] == sym and p["side"] != side for p in portfolio.get("positions", [])
        )
        reasons, warnings, info = [], [], []
        fp = order_fingerprint(ord_item)
        max_loss = float(plan_info.get("max_loss") or 0)
        rr = float(plan_info.get("reward_risk") or 0)
        notional = float(plan_info.get("notional_usd") or 0)

        if not is_exit:
            if sym in [b.upper() for b in (cfg.get("blocked") or [])]:
                reasons.append(f"blocked: {sym} is on blocked pairs list")
            if not inst["mode_247"] and not clocks["fx_open"]:
                reasons.append("market closed: FX/Metals weekend close (Fri 22:00 – Sun 22:00 UTC)")
            if cfg.get("require_stop", True) and not ord_item.get("stop_loss_stop_price"):
                reasons.append("stop required: missing stop-loss price")
            if max_loss > float(cfg.get("max_loss_per_trade_usd", 100)) + 0.01:
                reasons.append(f"max loss: ${max_loss:.2f} exceeds ${cfg.get('max_loss_per_trade_usd', 100)} per trade")
            if rr < float(cfg.get("min_reward_risk", 1.0)):
                reasons.append(f"reward:risk {rr:.2f} below min {cfg.get('min_reward_risk', 1.0)}")
            if loss_today + max_loss > float(cfg.get("max_daily_loss_usd", 300)) + 0.01:
                reasons.append(f"daily loss: ${loss_today + max_loss:.2f} exceeds ${cfg.get('max_daily_loss_usd', 300)} limit")
            if entries_today >= int(cfg.get("max_trades_per_day", 5)):
                reasons.append(f"trades/day: {entries_today} of {cfg.get('max_trades_per_day', 5)} already used")
            if any(o.get("symbol") == sym and o.get("side") == side for o in today_placed):
                warnings.append(f"{sym} {side.upper()} already placed today")
            # Prop firm drawdown protection check
            prop_cfg = read_json("prop_config.json")
            if prop_cfg:
                journal = read_json("journal.json") or {"trades": []}
                start_b = float(prop_cfg.get("account_size", 10000))
                real_tot = sum(float(t.get("pnl_usd") or 0) for t in journal.get("trades", []))
                real_day = sum(float(t.get("pnl_usd") or 0) for t in journal.get("trades", []) if t.get("date") == today_str)
                d_lim = start_b * float(prop_cfg.get("daily_dd_pct", 5.0)) / 100.0
                m_lim = start_b * float(prop_cfg.get("max_dd_pct", 10.0)) / 100.0
                if max(0.0, -real_day) + max_loss > d_lim + 0.01:
                    reasons.append(f"prop daily drawdown: ${max(0.0, -real_day) + max_loss:.2f} exceeds ${d_lim:.0f} ({prop_cfg.get('daily_dd_pct', 5)}% daily limit)")
                if max(0.0, -real_tot) + max_loss > m_lim + 0.01:
                    reasons.append(f"prop max loss protection: total drawdown would breach ${m_lim:.0f} ({prop_cfg.get('max_dd_pct', 10)}% max limit)")

        verdict = "BLOCK" if reasons else "PASS"
        if verdict == "PASS":
            passed_cnt += 1
            if not is_exit:
                cash = max(0.0, cash - notional)
            info.append(f"{side.upper()} {ord_item['qty']} {inst['unit']} ({ord_item.get('lots', '')} lots) · Max loss ${max_loss:.2f} · R:R {rr:.2f}")
        else:
            blocked_cnt += 1

        results.append({
            "index": idx,
            "symbol": sym,
            "side": side,
            "kind": "exit" if is_exit else "entry",
            "fingerprint": fp,
            "verdict": verdict,
            "reasons": reasons,
            "warnings": warnings,
            "info": info,
            "max_loss": max_loss,
            "reward_risk": rr,
        })

    doc = {
        "date": today_str,
        "now_utc": now_utc.strftime("%Y-%m-%d %H:%M UTC"),
        "paper": True,
        "results": results,
        "pass": passed_cnt,
        "block": blocked_cnt,
        "cash_after": round(cash, 2),
        "today": {
            "entries_placed": entries_today,
            "loss_at_risk": round(loss_today, 2),
        },
    }
    if write:
        write_json(os.path.join("state", "risk.json"), doc)
    return doc


# ---------------------------------------------------------------- Skill 7: 3-Gate Paper Broker

def broker_action(action="show", index=1, reply="", status="placed", symbol=None, note=""):
    now_utc = dt.datetime.now(dt.timezone.utc)
    today_str = now_utc.strftime("%Y-%m-%d")
    ts_str = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    orders_doc = read_json("orders.json") or {"orders": []}
    risk_doc = read_json(os.path.join("state", "risk.json")) or {}
    broker_doc = read_json(os.path.join("state", "broker.json")) or {"orders": []}
    cfg = read_json("config.json") or DEFAULT_FX_CONFIG
    portfolio = read_json("portfolio.json") or {"cash": float(cfg.get("budget", 10000)), "positions": []}

    risk_by_fp = {r["fingerprint"]: r for r in (risk_doc.get("results") or []) if risk_doc.get("date") == today_str}
    approved_fps = {o["fingerprint"] for o in broker_doc["orders"] if o.get("date") == today_str and o.get("status") == "approved"}

    def build_tickets():
        out = []
        for idx, o in enumerate(orders_doc.get("orders") or [], 1):
            fp = order_fingerprint(o)
            rk = risk_by_fp.get(fp)
            ready = bool(rk and rk.get("verdict") == "PASS")
            st_msg = "READY: Risk PASS" if ready else (f"BLOCKED: {'; '.join(rk.get('reasons', []))}" if rk else "Run Risk Check first")
            payload = {k: o[k] for k in ("symbol", "side", "qty", "type", "time_in_force", "order_class", "take_profit_limit_price", "stop_loss_stop_price") if k in o}
            out.append({
                "index": idx,
                "ready": ready,
                "approved": fp in approved_fps,
                "status": st_msg,
                "plain": o.get("why") or f"{o['side'].upper()} {o['qty']} {o['symbol']}",
                "fingerprint": fp,
                "paper": True,
                "tool_input": payload,
                "order": o,
            })
        return out

    msg = ""
    ok = True
    if action == "approve":
        tickets = build_tickets()
        t = next((x for x in tickets if x["index"] == int(index)), None)
        if not t or not t["ready"]:
            ok = False
            msg = "Ticket is not READY (must pass Risk Check today)."
        elif not str(reply).strip().lower().startswith("yes"):
            ok = False
            msg = 'Not recorded: reply must start with "yes".'
        else:
            o = t["order"]
            broker_doc["orders"].append({
                "at": ts_str, "date": today_str, "index": t["index"], "fingerprint": t["fingerprint"],
                "symbol": o["symbol"], "side": o["side"], "qty": o["qty"], "kind": "exit" if o.get("kind") == "exit" else "entry",
                "max_loss": (o.get("plan") or {}).get("max_loss", 0), "status": "approved", "plain": t["plain"],
            })
            write_json(os.path.join("state", "broker.json"), broker_doc)
            msg = f"Recorded your yes for {o['symbol']} {o['side'].upper()}."

    elif action == "result":
        tickets = build_tickets()
        t = next((x for x in tickets if x["index"] == int(index)), None)
        if not t or not t["approved"]:
            ok = False
            msg = "Gate 2 required: type 'yes' and click Approve first."
        else:
            o = t["order"]
            if status == "placed":
                entry_px = (o.get("plan") or {}).get("entry") or (read_json("prices.json") or {}).get("prices", {}).get(o["symbol"]) or 0
                is_exit = o.get("kind") == "exit"
                broker_doc["orders"].append({
                    "at": ts_str, "date": today_str, "index": t["index"], "fingerprint": t["fingerprint"],
                    "symbol": o["symbol"], "side": o["side"], "qty": o["qty"], "kind": "exit" if is_exit else "entry",
                    "max_loss": (o.get("plan") or {}).get("max_loss", 0), "status": "placed",
                    "broker_order_id": f"PAPER-{int(time.time())%10000}", "plain": t["plain"],
                })
                if is_exit:
                    old_pos = next((p for p in portfolio["positions"] if p["symbol"] == o["symbol"]), None)
                    portfolio["positions"] = [p for p in portfolio["positions"] if p["symbol"] != o["symbol"]]
                    notional = float((o.get("plan") or {}).get("notional_usd") or 0)
                    portfolio["cash"] = round(float(portfolio["cash"]) + notional, 2)
                    if old_pos:
                        try:
                            import analytics_engine as _ae
                            _ae.record_journal_trade(
                                old_pos["symbol"], old_pos["side"], old_pos["qty"],
                                old_pos["entry"], entry_px, old_pos.get("stop"), old_pos.get("target")
                            )
                        except Exception:
                            pass
                else:
                    portfolio["positions"].append({
                        "symbol": o["symbol"], "side": o["side"], "qty": float(o["qty"]),
                        "lots": o.get("lots"), "unit": o.get("unit"), "entry": entry_px,
                        "stop": o.get("stop_loss_stop_price"), "target": o.get("take_profit_limit_price"),
                        "notional_usd": (o.get("plan") or {}).get("notional_usd", 0),
                    })
                    portfolio["cash"] = round(max(0.0, float(portfolio["cash"]) - float((o.get("plan") or {}).get("notional_usd", 0))), 2)
                write_json("portfolio.json", portfolio)
                write_json(os.path.join("state", "broker.json"), broker_doc)
                msg = f"Paper fill recorded: {o['side'].upper()} {o['qty']} {o['symbol']} @ {entry_px}."
            else:
                broker_doc["orders"].append({
                    "at": ts_str, "date": today_str, "index": t["index"], "fingerprint": t["fingerprint"],
                    "symbol": o["symbol"], "side": o["side"], "status": status, "plain": note or t["plain"],
                })
                write_json(os.path.join("state", "broker.json"), broker_doc)
                msg = f"Order marked {status}."

    elif action == "flatten":
        sym = (symbol or "XAUUSD").upper()
        pos = next((p for p in portfolio.get("positions", []) if p["symbol"] == sym), None)
        if not pos:
            ok = False
            msg = f"No open paper position for {sym}."
        else:
            close_side = "sell" if pos["side"] == "buy" else "buy"
            exit_ord = {
                "symbol": sym, "side": close_side, "qty": str(pos["qty"]), "lots": pos.get("lots"),
                "unit": pos.get("unit"), "type": "market", "time_in_force": "gtc", "kind": "exit",
                "why": f"Flatten open {sym} position ({pos['qty']} {pos.get('unit','')})",
                "plan": {"notional_usd": pos.get("notional_usd", 0), "reward_risk": 1.0, "max_loss": 0},
            }
            write_json("orders.json", {"created_by": "fx-broker", "created_at": ts_str, "paper": True, "orders": [exit_ord]})
            msg = f"Created flatten ticket for {sym}. Run Risk Check -> Approve -> Allow once."

    return {
        "ok": ok,
        "message": msg,
        "tickets": build_tickets(),
        "broker_state": broker_doc,
        "portfolio": portfolio,
    }


# ---------------------------------------------------------------- Skill 8: Alerts & Quotes

def alerts_action(action="check", symbol="XAUUSD", rule_type="above", value=None, rule_id=None):
    now_utc = dt.datetime.now(dt.timezone.utc)
    alerts_doc = read_json("alerts.json") or {"rules": []}
    alerts_state = read_json(os.path.join("state", "alerts.json")) or {}
    prices_doc = read_json("prices.json") or {"prices": {}}
    rings = []

    if action == "add_plan":
        plan = read_json("plan.json")
        if not plan:
            raise ValueError("No trader/plan.json yet.")
        sym = plan["symbol"]
        side = plan.get("side", "buy")
        stop_t = "below" if side == "buy" else "above"
        tgt_t = "above" if side == "buy" else "below"
        new_rules = [
            {"id": f"{sym.lower()}-plan-stop", "symbol": sym, "type": stop_t, "price": plan["stop"], "note": f"Plan Stop ({plan['stop_label']})"},
            {"id": f"{sym.lower()}-plan-target", "symbol": sym, "type": tgt_t, "price": plan["target"], "note": f"Plan Target ({plan['target_label']})"},
        ]
        existing_ids = {r["id"] for r in new_rules}
        alerts_doc["rules"] = [r for r in alerts_doc["rules"] if r["id"] not in existing_ids] + new_rules
        write_json("alerts.json", alerts_doc)

    elif action == "add":
        sym = (symbol or "XAUUSD").upper()
        inst = get_inst(sym)
        val = float(value)
        rid = f"{sym.lower()}-{rule_type}-{int(time.time())%10000}"
        note = f"{sym} {rule_type} {val}"
        alerts_doc["rules"].append({"id": rid, "symbol": sym, "type": rule_type, "price": val if rule_type != "pct" else None, "pct": val if rule_type == "pct" else None, "note": note})
        write_json("alerts.json", alerts_doc)

    elif action == "reset":
        if rule_id:
            alerts_state.pop(rule_id, None)
        else:
            alerts_state = {}
        write_json(os.path.join("state", "alerts.json"), alerts_state)

    elif action == "delete":
        alerts_doc["rules"] = [r for r in alerts_doc["rules"] if r["id"] != rule_id]
        write_json("alerts.json", alerts_doc)

    # Refresh quotes for watched symbols + active symbol
    watch_syms = list({(symbol or "XAUUSD").upper()} | {r["symbol"] for r in alerts_doc["rules"] if r.get("symbol")})
    quotes = {}
    for s in watch_syms:
        inst = get_inst(s)
        try:
            raw = fetch_yahoo_chart(inst["yahoo"], rng="1d", interval="5m", ttl_sec=25)
            p = parse_bars(raw, inst)
            if p["price"] is not None:
                quotes[s] = p
                prices_doc["prices"][s] = p["price"]
        except Exception:
            pass
    prices_doc["as_of"] = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    write_json("prices.json", prices_doc)

    if action == "check":
        for r in alerts_doc["rules"]:
            if alerts_state.get(r["id"], {}).get("triggered_at"):
                continue
            q = quotes.get(r.get("symbol"))
            if not q:
                continue
            px = q["price"]
            prev = q.get("prev_close") or px
            hit = False
            if r["type"] == "above" and r.get("price") is not None and px >= float(r["price"]):
                hit = True
            elif r["type"] == "below" and r.get("price") is not None and px <= float(r["price"]):
                hit = True
            elif r["type"] == "pct" and r.get("pct") is not None and prev:
                if abs((px / prev - 1.0) * 100.0) >= float(r["pct"]):
                    hit = True
            if hit:
                msg = f"ALERT {r['symbol']}: price {px} hit {r['type']} {r.get('price') or r.get('pct')}"
                alerts_state[r["id"]] = {"triggered_at": fmt_ist(now_utc), "message": msg}
                rings.append({"id": r["id"], "message": msg})
        write_json(os.path.join("state", "alerts.json"), alerts_state)

    return {
        "clocks": global_sessions(now_utc),
        "alerts_doc": alerts_doc,
        "alerts_state": alerts_state,
        "prices": prices_doc,
        "rings": rings,
    }


# ---------------------------------------------------------------- Skill 9: Macro / FX / Crypto News

def fetch_chart_series(symbol="XAUUSD", interval="5m"):
    """Fetch deep multi-timeframe OHLCV + EMA20/EMA50/BB20/RSI14 for Lightweight Charts."""
    inst = get_inst(symbol)
    iv = (interval or "5m").lower()
    mapping = {
        "1m": ("1d", "1m", 60),
        "5m": ("5d", "5m", 300),
        "15m": ("1mo", "15m", 900),
        "1h": ("3mo", "1h", 3600),
        "4h": ("3mo", "1h", 14400),
        "1d": ("1y", "1d", 86400),
    }
    rng, y_iv, step = mapping.get(iv, ("5d", "5m", 300))
    raw = fetch_yahoo_chart(inst["yahoo"], rng=rng, interval=y_iv, ttl_sec=30 if iv in ("1m", "5m") else 120)
    parsed = parse_bars(raw, inst)
    bars = parsed["bars"]

    if iv == "4h":
        buckets = {}
        for b in bars:
            bucket_ts = (b["ts"] // 14400) * 14400
            if bucket_ts not in buckets:
                buckets[bucket_ts] = {"ts": bucket_ts, "o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"], "v": b["v"]}
            else:
                cur = buckets[bucket_ts]
                cur["h"] = max(cur["h"], b["h"])
                cur["l"] = min(cur["l"], b["l"])
                cur["c"] = b["c"]
                cur["v"] += b["v"]
        bars = [buckets[k] for k in sorted(buckets)]

    # Deduplicate & sort timestamps strictly ascending (required by Lightweight Charts)
    seen = set()
    clean = []
    for b in bars:
        t = int(b["ts"])
        if t in seen:
            continue
        seen.add(t)
        clean.append({
            "time": t,
            "open": r_inst(b["o"], inst),
            "high": r_inst(b["h"], inst),
            "low": r_inst(b["l"], inst),
            "close": r_inst(b["c"], inst),
            "volume": int(b.get("v") or 0),
        })

    # Compute EMA(20), EMA(50), Bollinger Bands(20, 2), RSI(14)
    def calc_ema(period):
        out = []
        k = 2.0 / (period + 1.0)
        val = None
        for idx, c in enumerate(clean):
            px = c["close"]
            if val is None:
                if idx + 1 >= period:
                    val = sum(x["close"] for x in clean[:period]) / period
                    out.append({"time": c["time"], "value": r_inst(val, inst)})
            else:
                val = px * k + val * (1.0 - k)
                out.append({"time": c["time"], "value": r_inst(val, inst)})
        return out

    bb_up, bb_mid, bb_lo = [], [], []
    for i in range(19, len(clean)):
        win = [x["close"] for x in clean[i - 19:i + 1]]
        mean = sum(win) / 20.0
        var = sum((x - mean) ** 2 for x in win) / 20.0
        sd = math.sqrt(var)
        t = clean[i]["time"]
        bb_up.append({"time": t, "value": r_inst(mean + 2.0 * sd, inst)})
        bb_mid.append({"time": t, "value": r_inst(mean, inst)})
        bb_lo.append({"time": t, "value": r_inst(mean - 2.0 * sd, inst)})

    rsi_series = []
    if len(clean) >= 15:
        gains, losses = [], []
        for i in range(1, 15):
            d = clean[i]["close"] - clean[i - 1]["close"]
            gains.append(max(0.0, d))
            losses.append(max(0.0, -d))
        ag = sum(gains) / 14.0
        al = sum(losses) / 14.0
        rs0 = (ag / al) if al > 0 else 999.0
        rsi_series.append({"time": clean[14]["time"], "value": round(100.0 - 100.0 / (1.0 + rs0), 2)})
        for i in range(15, len(clean)):
            d = clean[i]["close"] - clean[i - 1]["close"]
            ag = (ag * 13.0 + max(0.0, d)) / 14.0
            al = (al * 13.0 + max(0.0, -d)) / 14.0
            rsi_val = 100.0 if al == 0 else (100.0 - 100.0 / (1.0 + ag / al))
            rsi_series.append({"time": clean[i]["time"], "value": round(rsi_val, 2)})

    return {
        "symbol": inst["symbol"],
        "tv": inst.get("tv", inst["symbol"]),
        "decimals": inst["decimals"],
        "pip": inst["pip"],
        "interval": iv,
        "candles": clean,
        "ema20": calc_ema(20),
        "ema50": calc_ema(50),
        "bb": {"upper": bb_up, "middle": bb_mid, "lower": bb_lo},
        "rsi14": rsi_series,
    }


def fetch_fx_news(symbol="XAUUSD", hours=72):
    inst = get_inst(symbol)
    # Query primary instrument + USD macro RSS for rich FX/Gold/BTC coverage
    queries = [inst["yahoo"]]
    if inst["category"] in ("Major FX", "Cross FX") and inst["yahoo"] != "EURUSD=X":
        queries.append("EURUSD=X")

    items = []
    seen_links = set()
    now_utc = dt.datetime.now(dt.timezone.utc)
    cutoff = now_utc - dt.timedelta(hours=float(hours))

    for ysym in queries:
        url = f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={urllib.parse.quote(ysym)}&region=US&lang=en-US"
        try:
            xml_text = _fetch_url(url, timeout=10)
            root = ET.fromstring(xml_text)
            for it in root.findall(".//item"):
                title = (it.findtext("title") or "").strip()
                link = (it.findtext("link") or "").strip()
                pub = (it.findtext("pubDate") or "").strip()
                if not title or link in seen_links:
                    continue
                seen_links.add(link)
                pub_dt = None
                try:
                    import email.utils
                    parsed_dt = email.utils.parsedate_to_datetime(pub)
                    if parsed_dt.tzinfo is None:
                        parsed_dt = parsed_dt.replace(tzinfo=dt.timezone.utc)
                    pub_dt = parsed_dt.astimezone(dt.timezone.utc)
                except Exception:
                    pass
                if pub_dt and pub_dt < cutoff:
                    continue
                tags = [name for name, pat in MACRO_TAGS if re.search(pat, title, re.I)]
                items.append({
                    "title": title,
                    "link": link,
                    "source": "Yahoo Finance",
                    "time": fmt_ist(pub_dt) if pub_dt else "",
                    "tags": tags,
                })
        except Exception:
            pass

    items.sort(key=lambda x: x["time"], reverse=True)
    return {"symbol": inst["symbol"], "items": items[:25]}
