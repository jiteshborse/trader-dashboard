#!/usr/bin/env python3
"""Advanced Trading Analytics, AI Intelligence, Prop Firm Risk & Skill Manager."""

import concurrent.futures
import datetime as dt
import json
import math
import os
import subprocess
import sys
import time

import fx_engine as fx

SKILLS_DIR = os.path.join(fx.ROOT, ".agents", "skills")
FIXTURES_DIR = os.path.join(fx.ROOT, "repo", "tests", "fixtures")

PROP_PRESETS = {
    "ftmo_2step": {
        "preset": "ftmo_2step",
        "label": "FTMO / Standard 2-Step (5% Daily / 10% Max)",
        "account_size": 10000.0,
        "daily_dd_pct": 5.0,
        "max_dd_pct": 10.0,
        "profit_target_pct": 10.0,
        "max_risk_per_trade_pct": 1.5,
        "min_trading_days": 4,
        "auto_lock_pct": 90.0,
        "stop_required": True,
    },
    "aggressive": {
        "preset": "aggressive",
        "label": "1-Step Challenge (4% Daily / 8% Max)",
        "account_size": 10000.0,
        "daily_dd_pct": 4.0,
        "max_dd_pct": 8.0,
        "profit_target_pct": 10.0,
        "max_risk_per_trade_pct": 2.0,
        "min_trading_days": 3,
        "auto_lock_pct": 85.0,
        "stop_required": True,
    },
    "conservative": {
        "preset": "conservative",
        "label": "Conservative Funded (2% Daily / 5% Max)",
        "account_size": 10000.0,
        "daily_dd_pct": 2.0,
        "max_dd_pct": 5.0,
        "profit_target_pct": 8.0,
        "max_risk_per_trade_pct": 1.0,
        "min_trading_days": 5,
        "auto_lock_pct": 80.0,
        "stop_required": True,
    },
}

ALL_11_SKILLS = [
    {"id": "trader-scanner",     "num": "01", "name": "Chart Scanner",      "scope": "FX / Metals / BTC", "desc": "Scans all 13 FX, Gold, Silver & BTC pairs for session ORB, 20-bar breakouts & RSI."},
    {"id": "trader-news",        "num": "02", "name": "News Monitor",       "scope": "FX / Metals / BTC", "desc": "Fetches macro, central-bank, bullion & crypto headlines with keyword tagging."},
    {"id": "trader-entry",       "num": "03", "name": "Entry Timer",        "scope": "FX / Metals / BTC", "desc": "Detects closed-bar session Opening Range or custom level breakouts."},
    {"id": "trader-exit",        "num": "04", "name": "Exit Planner",       "scope": "FX / Metals / BTC", "desc": "Computes Stop-Loss, Profit Target, R:R and risk in pips/points."},
    {"id": "trader-timemachine", "num": "05", "name": "Time Machine",       "scope": "FX / Metals / BTC", "desc": "Runs 5,000-10,000 Monte Carlo session replays + historical backtest from 60d 5m bars."},
    {"id": "trader-budget",      "num": "06", "name": "Budget & Lot Sizer", "scope": "FX / Metals / BTC", "desc": "Sizes position in FX lots, Gold oz or BTC coins within Max Loss & caps."},
    {"id": "trader-risk",        "num": "07", "name": "Risk Manager",       "scope": "FX / Metals / BTC", "desc": "Enforces stop required, max loss, R:R, daily drawdown & Prop Firm limits."},
    {"id": "trader-broker",      "num": "08", "name": "Order Executor",     "scope": "FX / Metals / BTC", "desc": "3-gate paper execution ticket requiring Risk PASS + explicit 'yes'."},
    {"id": "trader-alerts",      "num": "09", "name": "Price Alerts",       "scope": "FX / Metals / BTC", "desc": "Watches stop, target, % move & custom price triggers with global session clocks."},
    {"id": "trader-analyst",     "num": "10", "name": "Earnings Analyst",   "scope": "US Equity Ref",     "desc": "SEC EDGAR XBRL quarterly financials & 10-Q/8-K filings (offline fixture/live SEC)."},
    {"id": "trader-pelosi",      "num": "11", "name": "Congress Tracker",   "scope": "US Equity Ref",     "desc": "House Clerk STOCK Act Periodic Transaction Reports (PTR) index & parser."},
]


def get_prop_config():
    cfg = fx.read_json("prop_config.json")
    if not cfg:
        base = dict(PROP_PRESETS["ftmo_2step"])
        main_cfg = fx.read_json("config.json") or {}
        if main_cfg.get("budget"):
            base["account_size"] = float(main_cfg["budget"])
        fx.write_json("prop_config.json", base)
        return base
    return cfg


def save_prop_config(new_cfg):
    base = dict(PROP_PRESETS.get(new_cfg.get("preset"), PROP_PRESETS["ftmo_2step"]))
    base.update(new_cfg)
    fx.write_json("prop_config.json", base)
    return base


# ---------------------------------------------------------------- 1. Advanced Trading Analytics

def record_journal_trade(symbol, side, qty, entry_px, exit_px, stop_px=None, target_px=None, risk_usd=100.0, session="London", setup="orb"):
    journal = fx.read_json("journal.json") or {"trades": []}
    inst = fx.get_inst(symbol)
    e = float(entry_px or 0)
    x = float(exit_px or e)
    q = float(qty or 0)
    if e <= 0:
        return None
    diff = (x - e) if side == "buy" else (e - x)
    usd_unit = 1.0 if inst["symbol"].startswith("USD") else 1.0
    if inst["symbol"].startswith("USD"):
        pnl_usd = round(q * (diff / x if x else 0), 2)
    else:
        pnl_usd = round(q * diff, 2)
    stop_dist = abs(e - float(stop_px)) if stop_px else 0.0
    pnl_r = round(diff / stop_dist, 2) if stop_dist > 0 else round(pnl_usd / max(1.0, float(risk_usd)), 2)
    now_utc = dt.datetime.now(dt.timezone.utc)
    trade = {
        "id": f"TRD-{int(time.time()*1000)%1000000}",
        "date": now_utc.strftime("%Y-%m-%d"),
        "closed_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "symbol": inst["symbol"],
        "side": side,
        "qty": q,
        "entry": fx.r_inst(e, inst),
        "exit": fx.r_inst(x, inst),
        "stop": stop_px,
        "target": target_px,
        "pnl_usd": pnl_usd,
        "pnl_r": pnl_r,
        "session": session,
        "setup": setup,
        "outcome": "win" if pnl_usd > 0 else ("loss" if pnl_usd < 0 else "flat"),
    }
    journal["trades"].append(trade)
    fx.write_json("journal.json", journal)
    return trade


def build_60d_backtest_trades(symbols=None, rr=1.5, risk_per_trade_usd=100.0):
    """Simulate real historical session ORB trades across the 60d 5m Yahoo history."""
    target_syms = symbols or ["XAUUSD", "BTCUSD", "EURUSD", "GBPUSD", "USDJPY", "XAGUSD"]
    session_defs = [("Tokyo", 0), ("London", 8), ("New York", 13)]

    def backtest_one(sym):
        inst = fx.get_inst(sym)
        try:
            raw = fx.fetch_yahoo_chart(inst["yahoo"], rng="60d", interval="5m", ttl_sec=300)
            parsed = fx.parse_bars(raw, inst)
            bars = [b for b in parsed["bars"] if b["ts"] % 300 == 0]
        except Exception:
            return []
        by_day = {}
        for b in bars:
            by_day.setdefault(b["dt"].strftime("%Y-%m-%d"), []).append(b)
        trades = []
        for day_str, dbars in sorted(by_day.items())[-45:]:
            if len(dbars) < 16:
                continue
            for sess_name, anchor_h in session_defs:
                if inst["mode_247"] and sess_name == "Tokyo":
                    sess_label = "Crypto 24/7"
                else:
                    sess_label = sess_name
                s_bars = [b for b in dbars if b["dt"].hour >= anchor_h]
                if len(s_bars) < 10:
                    continue
                orb = [b for b in s_bars if b["dt"].hour == anchor_h and b["dt"].minute < 15]
                if len(orb) < 3:
                    continue
                oh = max(b["h"] for b in orb)
                ol = min(b["l"] for b in orb)
                after = [b for b in s_bars if b["dt"] > orb[-1]["dt"]][:48]
                e_px, e_side, e_idx = None, None, None
                for k, b in enumerate(after):
                    if b["c"] > oh:
                        e_px, e_side, e_idx = b["c"], "buy", k
                        break
                    if b["c"] < ol:
                        e_px, e_side, e_idx = b["c"], "sell", k
                        break
                if e_px is None:
                    continue
                stop = (oh + ol) / 2.0
                risk = abs(e_px - stop)
                if risk <= 0:
                    continue
                tgt = e_px + rr * risk if e_side == "buy" else e_px - rr * risk
                outcome_r = None
                exit_px = after[-1]["c"]
                for b in after[e_idx + 1:]:
                    if e_side == "buy":
                        if b["l"] <= stop:
                            outcome_r = -1.0; exit_px = stop; break
                        if b["h"] >= tgt:
                            outcome_r = rr; exit_px = tgt; break
                    else:
                        if b["h"] >= stop:
                            outcome_r = -1.0; exit_px = stop; break
                        if b["l"] <= tgt:
                            outcome_r = rr; exit_px = tgt; break
                if outcome_r is None:
                    outcome_r = ((exit_px - e_px) / risk) if e_side == "buy" else ((e_px - exit_px) / risk)
                pnl_usd = round(outcome_r * risk_per_trade_usd, 2)
                trades.append({
                    "date": day_str,
                    "closed_at": f"{day_str}T{anchor_h:02d}:30:00Z",
                    "symbol": sym,
                    "side": e_side,
                    "entry": fx.r_inst(e_px, inst),
                    "exit": fx.r_inst(exit_px, inst),
                    "pnl_r": round(outcome_r, 2),
                    "pnl_usd": pnl_usd,
                    "session": sess_label,
                    "outcome": "win" if pnl_usd > 0 else ("loss" if pnl_usd < 0 else "flat"),
                })
        return trades

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        nested = list(pool.map(backtest_one, target_syms))
    all_trades = [t for sub in nested for t in sub]
    all_trades.sort(key=lambda x: (x["closed_at"], x["symbol"]))
    return all_trades


def compute_analytics(source="backtest"):
    cfg = fx.read_json("config.json") or fx.DEFAULT_FX_CONFIG
    start_eq = float(cfg.get("budget", 10000.0))
    risk_unit = float(cfg.get("max_loss_per_trade_usd", 100.0))

    if source == "journal":
        trades = (fx.read_json("journal.json") or {}).get("trades") or []
    else:
        trades = build_60d_backtest_trades(risk_per_trade_usd=risk_unit)

    eq = start_eq
    peak = start_eq
    max_dd_usd = 0.0
    max_dd_pct = 0.0
    curve = [{"idx": 0, "label": "Start", "equity": round(eq, 2), "dd_usd": 0.0, "dd_pct": 0.0, "pnl_usd": 0.0}]

    wins, losses = [], []
    r_list = []
    by_sym, by_sess = {}, {}

    for idx, t in enumerate(trades, 1):
        pnl = float(t.get("pnl_usd") or 0.0)
        r_val = float(t.get("pnl_r") or 0.0)
        eq += pnl
        if eq > peak:
            peak = eq
        dd_usd = max(0.0, peak - eq)
        dd_pct = (dd_usd / peak * 100.0) if peak > 0 else 0.0
        if dd_usd > max_dd_usd:
            max_dd_usd = dd_usd
        if dd_pct > max_dd_pct:
            max_dd_pct = dd_pct

        curve.append({
            "idx": idx,
            "label": f"{t['date']} {t['symbol']}",
            "equity": round(eq, 2),
            "dd_usd": round(-dd_usd, 2),
            "dd_pct": round(-dd_pct, 2),
            "pnl_usd": round(pnl, 2),
        })
        r_list.append(r_val)
        if pnl > 0:
            wins.append(pnl)
        elif pnl < 0:
            losses.append(abs(pnl))

        for bucket_map, key in ((by_sym, t["symbol"]), (by_sess, t.get("session") or "Other")):
            b = bucket_map.setdefault(key, {"key": key, "trades": 0, "wins": 0, "gross_win": 0.0, "gross_loss": 0.0, "net_pnl": 0.0, "r_sum": 0.0})
            b["trades"] += 1
            if pnl > 0:
                b["wins"] += 1
                b["gross_win"] += pnl
            elif pnl < 0:
                b["gross_loss"] += abs(pnl)
            b["net_pnl"] += pnl
            b["r_sum"] += r_val

    n = len(trades)
    gross_win = sum(wins)
    gross_loss = sum(losses)
    win_rate = (len(wins) / n * 100.0) if n else 0.0
    pf = (gross_win / gross_loss) if gross_loss > 0 else (9.99 if gross_win > 0 else 0.0)
    avg_win = (gross_win / len(wins)) if wins else 0.0
    avg_loss = (gross_loss / len(losses)) if losses else 0.0
    expectancy_usd = ((eq - start_eq) / n) if n else 0.0
    expectancy_r = (sum(r_list) / n) if n else 0.0
    payoff = (avg_win / avg_loss) if avg_loss > 0 else 0.0

    def finalize_buckets(m):
        out = []
        for b in m.values():
            cnt = b["trades"]
            gl = b["gross_loss"]
            out.append({
                "key": b["key"],
                "trades": cnt,
                "win_rate": round(b["wins"] / cnt * 100.0, 1) if cnt else 0.0,
                "profit_factor": round(b["gross_win"] / gl, 2) if gl > 0 else (9.99 if b["gross_win"] > 0 else 0.0),
                "avg_r": round(b["r_sum"] / cnt, 2) if cnt else 0.0,
                "net_pnl": round(b["net_pnl"], 2),
            })
        out.sort(key=lambda x: x["net_pnl"], reverse=True)
        return out

    return {
        "source": source,
        "start_equity": round(start_eq, 2),
        "end_equity": round(eq, 2),
        "peak_equity": round(peak, 2),
        "net_pnl_usd": round(eq - start_eq, 2),
        "total_trades": n,
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": round(win_rate, 1),
        "profit_factor": round(pf, 2),
        "expectancy_usd": round(expectancy_usd, 2),
        "expectancy_r": round(expectancy_r, 3),
        "avg_win_usd": round(avg_win, 2),
        "avg_loss_usd": round(avg_loss, 2),
        "payoff_ratio": round(payoff, 2),
        "max_drawdown_usd": round(max_dd_usd, 2),
        "max_drawdown_pct": round(max_dd_pct, 2),
        "equity_curve": curve[-180:],  # Keep chart crisp
        "by_instrument": finalize_buckets(by_sym),
        "by_session": finalize_buckets(by_sess),
        "recent_trades": trades[-12:][::-1],
    }


# ---------------------------------------------------------------- 2. AI Trading Intelligence

def compute_ai_intelligence(symbol="XAUUSD"):
    inst = fx.get_inst(symbol)
    dec = inst["decimals"]
    c5 = fx.fetch_chart_series(inst["symbol"], "5m")
    c1h = fx.fetch_chart_series(inst["symbol"], "1h")

    bars5 = c5.get("candles") or []
    bars1h = c1h.get("candles") or []
    if len(bars5) < 30 or len(bars1h) < 25:
        raise RuntimeError(f"Insufficient multi-timeframe data for AI analysis of {inst['symbol']}")

    px = bars5[-1]["close"]
    ema20_5 = c5["ema20"][-1]["value"] if c5.get("ema20") else px
    ema50_5 = c5["ema50"][-1]["value"] if c5.get("ema50") else px
    ema20_1h = c1h["ema20"][-1]["value"] if c1h.get("ema20") else px
    ema50_1h = c1h["ema50"][-1]["value"] if c1h.get("ema50") else px
    rsi5 = c5["rsi14"][-1]["value"] if c5.get("rsi14") else 50.0
    rsi1h = c1h["rsi14"][-1]["value"] if c1h.get("rsi14") else 50.0

    # Volatility (ATR14 on 5m & BB width)
    trs = [max(bars5[i]["high"] - bars5[i]["low"], abs(bars5[i]["high"] - bars5[i - 1]["close"]), abs(bars5[i]["low"] - bars5[i - 1]["close"])) for i in range(-14, 0)]
    atr5 = sum(trs) / len(trs)
    atr_pips = round(atr5 / inst["pip"], 1)
    bb_up = c5["bb"]["upper"][-1]["value"] if c5["bb"]["upper"] else px
    bb_lo = c5["bb"]["lower"][-1]["value"] if c5["bb"]["lower"] else px
    bb_width_pct = round(((bb_up - bb_lo) / px) * 100.0, 3) if px else 0.0

    # Determine Regime & Directional Bias
    bull_5 = px > ema20_5 and ema20_5 >= ema50_5
    bear_5 = px < ema20_5 and ema20_5 <= ema50_5
    bull_1h = px > ema20_1h and ema20_1h >= ema50_1h
    bear_1h = px < ema20_1h and ema20_1h <= ema50_1h

    entry_doc = fx.read_json("entry.json") or {}
    plan_doc = fx.read_json("plan.json") or {}
    tm_doc = fx.read_json("timemachine.json") or {}
    clocks = fx.global_sessions()

    active_side = (plan_doc.get("side") if plan_doc.get("symbol") == inst["symbol"] else None) or \
                  (entry_doc.get("side") if entry_doc.get("symbol") == inst["symbol"] else None) or \
                  ("buy" if (bull_5 or bull_1h) else ("sell" if (bear_5 or bear_1h) else "buy"))

    if bull_5 and bull_1h:
        regime = "Trending Bullish (MTF Aligned)"
    elif bear_5 and bear_1h:
        regime = "Trending Bearish (MTF Aligned)"
    elif bb_width_pct < 0.25:
        regime = "Compression / Volatility Squeeze"
    elif (bull_5 and bear_1h) or (bear_5 and bull_1h):
        regime = "Counter-Trend Pullback / Rotation"
    else:
        regime = "Consolidating / Ranging"

    # Support & Resistance from last 48 1h bars
    hi_1h = fx.r_inst(max(b["high"] for b in bars1h[-48:]), inst)
    lo_1h = fx.r_inst(min(b["low"] for b in bars1h[-48:]), inst)

    # 6-Factor Setup Quality Scorecard (0 - 100)
    confluences = []
    score = 0

    # 1. Breakout / Trigger (20 pts)
    orb_ok = entry_doc.get("symbol") == inst["symbol"] and entry_doc.get("status") == "triggered"
    pts1 = 20 if orb_ok else 6
    score += pts1
    confluences.append({
        "name": "Session ORB Trigger",
        "passed": orb_ok,
        "points": f"{pts1}/20",
        "detail": entry_doc.get("reason") if entry_doc.get("symbol") == inst["symbol"] else "No confirmed ORB close yet",
    })

    # 2. MTF Trend Alignment (20 pts)
    mtf_ok = (active_side == "buy" and bull_5 and bull_1h) or (active_side == "sell" and bear_5 and bear_1h)
    partial_mtf = (active_side == "buy" and (bull_5 or bull_1h)) or (active_side == "sell" and (bear_5 or bear_1h))
    pts2 = 20 if mtf_ok else (12 if partial_mtf else 4)
    score += pts2
    confluences.append({
        "name": "5m + 1h EMA Alignment",
        "passed": mtf_ok,
        "points": f"{pts2}/20",
        "detail": f"5m EMA20/50 {'Bull' if bull_5 else ('Bear' if bear_5 else 'Mixed')} · 1h {'Bull' if bull_1h else ('Bear' if bear_1h else 'Mixed')}",
    })

    # 3. Momentum RSI Sweet Spot (15 pts)
    rsi_ok = (active_side == "buy" and 42 <= rsi5 <= 68) or (active_side == "sell" and 32 <= rsi5 <= 58)
    pts3 = 15 if rsi_ok else 6
    score += pts3
    confluences.append({
        "name": "Momentum RSI(14) Zone",
        "passed": rsi_ok,
        "points": f"{pts3}/15",
        "detail": f"5m RSI {rsi5} · 1h RSI {rsi1h} ({'Ideal room to run' if rsi_ok else 'Stretched / Exhausted'})",
    })

    # 4. Time Machine Edge (20 pts)
    tm_ok = False
    tm_detail = "Run Time Machine on this pair to score historical edge"
    pts4 = 8
    if tm_doc.get("plan", {}).get("symbol") == inst["symbol"]:
        avg_r = float(tm_doc.get("mc", {}).get("avg_R", 0))
        tm_ok = avg_r > 0.02
        pts4 = 20 if avg_r >= 0.08 else (14 if avg_r > 0 else 5)
        tm_detail = f"MC Avg R {avg_r:+.3f} · Target {tm_doc['mc']['p_target']*100:.1f}% vs Stop {tm_doc['mc']['p_stop']*100:.1f}%"
    score += pts4
    confluences.append({"name": "60d Statistical Edge", "passed": tm_ok, "points": f"{pts4}/20", "detail": tm_detail})

    # 5. Risk:Reward Ratio (15 pts)
    rr_val = float(plan_doc.get("reward_risk") or 0) if plan_doc.get("symbol") == inst["symbol"] else 1.5
    rr_ok = rr_val >= 1.5
    pts5 = 15 if rr_val >= 2.0 else (12 if rr_val >= 1.5 else 6)
    score += pts5
    confluences.append({"name": "Risk : Reward Structure", "passed": rr_ok, "points": f"{pts5}/15", "detail": f"Planned R:R {rr_val:.2f}R (Target >= 1.5R)"})

    # 6. Liquidity & Session Window (10 pts)
    liq_ok = inst["mode_247"] or ("London" in clocks["active_sessions"] or "New York" in clocks["active_sessions"])
    pts6 = 10 if liq_ok else 4
    score += pts6
    confluences.append({
        "name": "Session Liquidity",
        "passed": liq_ok,
        "points": f"{pts6}/10",
        "detail": "24/7 Crypto liquidity" if inst["mode_247"] else f"Active sessions: {', '.join(clocks['active_sessions']) or 'Off-hours'}",
    })

    grade = "A+" if score >= 88 else ("A" if score >= 78 else ("B" if score >= 65 else ("C" if score >= 50 else "SKIP")))
    dir_txt = "Bullish Long" if active_side == "buy" else "Bearish Short"
    inval = plan_doc.get("stop") if plan_doc.get("symbol") == inst["symbol"] else (lo_1h if active_side == "buy" else hi_1h)
    thesis = (
        f"{inst['symbol']} is currently in a {regime.lower()} structure at {fx.r_inst(px, inst)} "
        f"(5m ATR {atr_pips} pips, BB width {bb_width_pct}%). "
        f"Bias favors {dir_txt} while price holds {'above' if active_side == 'buy' else 'below'} "
        f"invalidation at {fx.r_inst(inval, inst)}."
    )

    return {
        "symbol": inst["symbol"],
        "price": fx.r_inst(px, inst),
        "decimals": dec,
        "regime": regime,
        "bias": dir_txt,
        "score": score,
        "grade": grade,
        "atr_pips": atr_pips,
        "bb_width_pct": bb_width_pct,
        "rsi_5m": rsi5,
        "rsi_1h": rsi1h,
        "support_48h": lo_1h,
        "resistance_48h": hi_1h,
        "invalidation": fx.r_inst(inval, inst),
        "thesis": thesis,
        "confluences": confluences,
    }


# ---------------------------------------------------------------- 3. Prop Firm Risk Monitor

def compute_prop_risk():
    pcfg = get_prop_config()
    portfolio = fx.read_json("portfolio.json") or {"cash": pcfg["account_size"], "positions": []}
    journal = fx.read_json("journal.json") or {"trades": []}
    risk_doc = fx.read_json(os.path.join("state", "risk.json")) or {}
    orders_doc = fx.read_json("orders.json") or {"orders": []}

    start_bal = float(pcfg.get("account_size", 10000.0))
    today_str = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")

    trades = journal.get("trades") or []
    realized_total = sum(float(t.get("pnl_usd") or 0) for t in trades)
    realized_today = sum(float(t.get("pnl_usd") or 0) for t in trades if t.get("date") == today_str)

    current_eq = round(start_bal + realized_total, 2)
    day_start_eq = round(current_eq - realized_today, 2)

    # Open stop risk from open positions + active proposed order
    open_risk = 0.0
    has_missing_stop = False
    for p in portfolio.get("positions") or []:
        if not p.get("stop"):
            has_missing_stop = True
        else:
            open_risk += abs(float(p["entry"]) - float(p["stop"])) * float(p["qty"])
    pending_risk = sum(float((o.get("plan") or {}).get("max_loss") or 0) for o in (orders_doc.get("orders") or []))

    daily_limit_usd = round(day_start_eq * float(pcfg.get("daily_dd_pct", 5.0)) / 100.0, 2)
    daily_loss_used = round(max(0.0, -realized_today) + open_risk, 2)
    daily_dd_pct_used = round((daily_loss_used / daily_limit_usd * 100.0) if daily_limit_usd > 0 else 0.0, 1)
    daily_remaining = round(max(0.0, daily_limit_usd - daily_loss_used), 2)

    max_limit_usd = round(start_bal * float(pcfg.get("max_dd_pct", 10.0)) / 100.0, 2)
    eq_floor = round(start_bal - max_limit_usd, 2)
    total_dd_used = round(max(0.0, start_bal - (current_eq - open_risk)), 2)
    max_dd_pct_used = round((total_dd_used / max_limit_usd * 100.0) if max_limit_usd > 0 else 0.0, 1)
    max_remaining = round(max(0.0, current_eq - open_risk - eq_floor), 2)

    profit_target_usd = round(start_bal * float(pcfg.get("profit_target_pct", 10.0)) / 100.0, 2)
    profit_progress_pct = round((realized_total / profit_target_usd * 100.0) if profit_target_usd > 0 else 0.0, 1)

    trading_days = len({t.get("date") for t in trades if t.get("date")})
    auto_lock = float(pcfg.get("auto_lock_pct", 90.0))
    if daily_dd_pct_used >= 100.0 or max_dd_pct_used >= 100.0:
        lock_status = "BREACHED / LOCKED"
    elif daily_dd_pct_used >= auto_lock or max_dd_pct_used >= auto_lock:
        lock_status = "AUTO-LOCK WARNING"
    else:
        lock_status = "PROTECTED"

    max_trade_risk_usd = round(start_bal * float(pcfg.get("max_risk_per_trade_pct", 1.5)) / 100.0, 2)
    rules = [
        {"rule": "Daily Drawdown Limit",   "limit": f"-{pcfg['daily_dd_pct']}% (${daily_limit_usd:,.0f})",  "current": f"${daily_loss_used:,.2f} ({daily_dd_pct_used}%)", "status": "BREACH" if daily_dd_pct_used >= 100 else ("WARN" if daily_dd_pct_used >= auto_lock else "PASS")},
        {"rule": "Max Total Drawdown",     "limit": f"-{pcfg['max_dd_pct']}% (Floor ${eq_floor:,.0f})",   "current": f"${total_dd_used:,.2f} ({max_dd_pct_used}%)",   "status": "BREACH" if max_dd_pct_used >= 100 else ("WARN" if max_dd_pct_used >= auto_lock else "PASS")},
        {"rule": "Mandatory Stop-Loss",    "limit": "Required on every trade",                             "current": "Missing stop!" if has_missing_stop else "All protected", "status": "BREACH" if has_missing_stop else "PASS"},
        {"rule": "Max Risk Per Trade",     "limit": f"{pcfg['max_risk_per_trade_pct']}% (${max_trade_risk_usd:,.0f})", "current": f"Pending ${pending_risk:,.2f}", "status": "WARN" if pending_risk > max_trade_risk_usd else "PASS"},
        {"rule": "Profit Target Progress", "limit": f"+{pcfg['profit_target_pct']}% (${profit_target_usd:,.0f})", "current": f"${realized_total:,.2f} ({profit_progress_pct}%)", "status": "PASS" if realized_total >= profit_target_usd else "IN PROGRESS"},
        {"rule": "Minimum Trading Days",   "limit": f"{pcfg['min_trading_days']} days",                    "current": f"{trading_days} day(s) logged", "status": "PASS" if trading_days >= int(pcfg["min_trading_days"]) else "IN PROGRESS"},
    ]

    return {
        "config": pcfg,
        "current_equity": current_eq,
        "day_start_equity": day_start_eq,
        "realized_today_usd": round(realized_today, 2),
        "realized_total_usd": round(realized_total, 2),
        "open_risk_usd": round(open_risk, 2),
        "daily_limit_usd": daily_limit_usd,
        "daily_loss_used_usd": daily_loss_used,
        "daily_dd_pct_used": daily_dd_pct_used,
        "daily_remaining_usd": daily_remaining,
        "max_limit_usd": max_limit_usd,
        "equity_floor_usd": eq_floor,
        "total_dd_used_usd": total_dd_used,
        "max_dd_pct_used": max_dd_pct_used,
        "max_remaining_usd": max_remaining,
        "profit_target_usd": profit_target_usd,
        "profit_progress_pct": profit_progress_pct,
        "lock_status": lock_status,
        "rules": rules,
    }


# ---------------------------------------------------------------- 4. Agent & Skill Manager

def get_skills_status():
    logs_doc = fx.read_json(os.path.join("state", "skill_logs.json")) or {"last": {}, "logs": []}
    wl = fx.read_json("watchlist.json") or {}
    al = fx.read_json("alerts.json") or {"rules": []}
    al_st = fx.read_json(os.path.join("state", "alerts.json")) or {}
    cfg = fx.read_json("config.json") or fx.DEFAULT_FX_CONFIG
    rang = sum(1 for r in al.get("rules", []) if al_st.get(r["id"], {}).get("triggered_at"))

    items = []
    for s in ALL_11_SKILLS:
        last = logs_doc["last"].get(s["id"]) or {}
        items.append(dict(s, last_status=last.get("status", "READY"), last_at=last.get("at", "—"), duration_ms=last.get("duration_ms")))

    return {
        "skills": items,
        "logs": logs_doc.get("logs", [])[-40:][::-1],
        "scanner_status": {"scanned": wl.get("scanned", 0), "universe": wl.get("universe", 13), "hits": len(wl.get("hits") or []), "as_of": wl.get("as_of", "—")},
        "alert_status": {"rules": len(al.get("rules") or []), "rang": rang},
        "paper_mode": bool(cfg.get("paper", True)),
    }


def _append_skill_log(skill_id, status, duration_ms, summary, raw_output=""):
    logs_doc = fx.read_json(os.path.join("state", "skill_logs.json")) or {"last": {}, "logs": []}
    now_str = fx.fmt_ist(dt.datetime.now(dt.timezone.utc))
    entry = {
        "at": now_str,
        "skill": skill_id,
        "status": status,
        "duration_ms": duration_ms,
        "summary": summary,
        "output": (raw_output or "")[:2000],
    }
    logs_doc["last"][skill_id] = {"at": now_str, "status": status, "duration_ms": duration_ms}
    logs_doc["logs"] = (logs_doc.get("logs") or [])[-99:] + [entry]
    fx.write_json(os.path.join("state", "skill_logs.json"), logs_doc)
    return entry


def run_skill_action(skill_id, symbol="XAUUSD", session="auto"):
    t0 = time.time()
    sym = (symbol or "XAUUSD").upper()
    try:
        if skill_id == "trader-scanner":
            res = fx.scan_all_instruments(session)
            summary = f"Scanned {res['scanned']}/{res['universe']} FX/Metals/BTC pairs -> {len(res['hits'])} active setups."
        elif skill_id == "trader-news":
            res = fx.fetch_fx_news(sym, 72)
            summary = f"Fetched {len(res['items'])} macro/FX/crypto headlines for {sym}."
        elif skill_id == "trader-entry":
            res = fx.check_entry(sym, session=session, write=True)
            summary = f"{sym} status: {res['status'].upper()} ({res['reason']})"
        elif skill_id == "trader-exit":
            res = fx.plan_exit(sym, write=True)
            summary = f"Planned {res['symbol']} {res['side'].upper()}: Entry {res['entry']}, SL {res['stop']}, TP {res['target']} ({res['reward_risk']}R)."
        elif skill_id == "trader-timemachine":
            res = fx.run_timemachine(sym, replays=5000, write=True)
            summary = res["verdict"]
        elif skill_id == "trader-budget":
            res = fx.size_trade(write=True)
            sz = res["sizing"]
            summary = sz.get("refusal") or f"Sized {sz['qty']} {sz['unit']} ({sz['lots']} lots), bound by {sz['bound_by']}."
        elif skill_id == "trader-risk":
            res = fx.check_risk(write=True)
            r0 = res["results"][0]
            summary = f"{r0['verdict']}: {'; '.join(r0['reasons'] or r0['info'])}"
        elif skill_id == "trader-broker":
            res = fx.broker_action("show")
            t0_item = (res.get("tickets") or [{}])[0]
            summary = f"Ticket check: {t0_item.get('status', 'No active ticket')} (Paper 3-Gate)."
        elif skill_id == "trader-alerts":
            res = fx.alerts_action("check", sym)
            summary = f"Checked {len(res['alerts_doc']['rules'])} alert rule(s); {len(res['rings'])} rang."
        elif skill_id == "trader-analyst":
            script = os.path.join(SKILLS_DIR, "trader-analyst", "facts.py")
            off = os.path.join(FIXTURES_DIR, "trader-analyst")
            proc = subprocess.run([sys.executable, script, "AAPL", "--offline", off, "--user-agent", "SkillMgr mgr@example.org"], capture_output=True, text=True, timeout=20)
            res = {"stdout": proc.stdout, "stderr": proc.stderr}
            summary = "Ran US Equity XBRL reference check (AAPL offline fixture)."
        elif skill_id == "trader-pelosi":
            script = os.path.join(SKILLS_DIR, "trader-pelosi", "ptr.py")
            off = os.path.join(FIXTURES_DIR, "trader-pelosi", "2026FD.zip")
            proc = subprocess.run([sys.executable, script, "index", "--member", "pelosi", "--offline", off], capture_output=True, text=True, timeout=20)
            res = {"stdout": proc.stdout, "stderr": proc.stderr}
            summary = "Ran House Clerk PTR reference index (offline fixture)."
        else:
            raise ValueError(f"Unknown skill: {skill_id}")

        ms = int((time.time() - t0) * 1000)
        raw = res.get("stdout") if isinstance(res, dict) and "stdout" in res else json.dumps(res, indent=2)[:1500]
        log_entry = _append_skill_log(skill_id, "OK", ms, summary, raw)
        return {"ok": True, "log": log_entry, "result": res}
    except Exception as exc:
        ms = int((time.time() - t0) * 1000)
        log_entry = _append_skill_log(skill_id, "ERR", ms, str(exc), "")
        return {"ok": False, "log": log_entry, "error": str(exc)}


# ---------------------------------------------------------------- 5. Interactive Strategy Backtester

def run_strategy_backtest(symbol="XAUUSD", interval="15m", strategy="ema_cross", initial_capital=10000.0, risk_usd=100.0, rr=2.0, direction="both"):
    """Backtest selectable strategies across any Index, Metal, Crypto, or FX pair."""
    inst = fx.get_inst(symbol)
    iv = (interval or "15m").lower()
    if iv == "5m":
        raw = fx.fetch_yahoo_chart(inst["yahoo"], rng="60d", interval="5m", ttl_sec=120)
        parsed = fx.parse_bars(raw, inst)
        candles = [
            {"time": b["ts"], "open": fx.r_inst(b["o"], inst), "high": fx.r_inst(b["h"], inst),
             "low": fx.r_inst(b["l"], inst), "close": fx.r_inst(b["c"], inst), "volume": b["v"]}
            for b in parsed["bars"][-1200:]
        ]
    else:
        series = fx.fetch_chart_series(inst["symbol"], iv)
        candles = series.get("candles") or []

    if len(candles) < 60:
        raise RuntimeError(f"Not enough historical candles for {inst['symbol']} ({iv})")

    # Compute indicators aligned with candles
    closes = [c["close"] for c in candles]
    n = len(candles)
    ema20, ema50, atr14, rsi14, bb_up, bb_mid, bb_lo = [None]*n, [None]*n, [None]*n, [None]*n, [None]*n, [None]*n, [None]*n

    def fill_ema(period, arr):
        k = 2.0 / (period + 1.0)
        val = sum(closes[:period]) / period
        arr[period - 1] = val
        for i in range(period, n):
            val = closes[i] * k + val * (1.0 - k)
            arr[i] = val

    fill_ema(20, ema20)
    fill_ema(50, ema50)

    trs = [candles[i]["high"] - candles[i]["low"] if i == 0 else max(
        candles[i]["high"] - candles[i]["low"],
        abs(candles[i]["high"] - candles[i - 1]["close"]),
        abs(candles[i]["low"] - candles[i - 1]["close"]),
    ) for i in range(n)]
    for i in range(14, n):
        atr14[i] = sum(trs[i - 14:i]) / 14.0

    gains, losses = [max(0.0, closes[i] - closes[i - 1]) for i in range(1, 15)], [max(0.0, closes[i - 1] - closes[i]) for i in range(1, 15)]
    ag, al = sum(gains) / 14.0, sum(losses) / 14.0
    rsi14[14] = 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)
    for i in range(15, n):
        d = closes[i] - closes[i - 1]
        ag = (ag * 13.0 + max(0.0, d)) / 14.0
        al = (al * 13.0 + max(0.0, -d)) / 14.0
        rsi14[i] = 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)

    for i in range(19, n):
        win = closes[i - 19:i + 1]
        m = sum(win) / 20.0
        sd = math.sqrt(sum((x - m) ** 2 for x in win) / 20.0)
        bb_mid[i], bb_up[i], bb_lo[i] = m, m + 2.0 * sd, m - 2.0 * sd

    trades = []
    i = 52
    rr_val = float(rr or 2.0)
    risk_amt = float(risk_usd or 100.0)
    allow_long = direction in ("both", "buy", "long")
    allow_short = direction in ("both", "sell", "short")

    while i < n - 2:
        sig = None
        stop_px = None
        if strategy == "ema_cross":
            if allow_long and ema20[i - 1] <= ema50[i - 1] and ema20[i] > ema50[i]:
                sig = "buy"; stop_px = closes[i] - 1.5 * (atr14[i] or closes[i] * 0.003)
            elif allow_short and ema20[i - 1] >= ema50[i - 1] and ema20[i] < ema50[i]:
                sig = "sell"; stop_px = closes[i] + 1.5 * (atr14[i] or closes[i] * 0.003)
        elif strategy == "rsi_reversion":
            if allow_long and rsi14[i - 1] <= 30.0 and rsi14[i] > 30.0:
                sig = "buy"; stop_px = closes[i] - 1.5 * (atr14[i] or closes[i] * 0.003)
            elif allow_short and rsi14[i - 1] >= 70.0 and rsi14[i] < 70.0:
                sig = "sell"; stop_px = closes[i] + 1.5 * (atr14[i] or closes[i] * 0.003)
        elif strategy == "bb_breakout":
            if allow_long and closes[i - 1] <= bb_up[i - 1] and closes[i] > bb_up[i]:
                sig = "buy"; stop_px = bb_mid[i]
            elif allow_short and closes[i - 1] >= bb_lo[i - 1] and closes[i] < bb_lo[i]:
                sig = "sell"; stop_px = bb_mid[i]
        else:  # orb / swing range breakout (highest high / lowest low of prior 6 bars)
            hi6 = max(candles[k]["high"] for k in range(i - 6, i))
            lo6 = min(candles[k]["low"] for k in range(i - 6, i))
            if allow_long and closes[i] > hi6:
                sig = "buy"; stop_px = (hi6 + lo6) / 2.0
            elif allow_short and closes[i] < lo6:
                sig = "sell"; stop_px = (hi6 + lo6) / 2.0

        if not sig or stop_px is None:
            i += 1
            continue

        entry_px = closes[i]
        r_dist = abs(entry_px - stop_px)
        if r_dist <= 0:
            i += 1
            continue
        tgt_px = (entry_px + rr_val * r_dist) if sig == "buy" else (entry_px - rr_val * r_dist)

        exit_idx = min(n - 1, i + 48)
        exit_px = candles[exit_idx]["close"]
        out_r = None
        for j in range(i + 1, exit_idx + 1):
            b = candles[j]
            if sig == "buy":
                if b["low"] <= stop_px:
                    out_r = -1.0; exit_px = stop_px; exit_idx = j; break
                if b["high"] >= tgt_px:
                    out_r = rr_val; exit_px = tgt_px; exit_idx = j; break
            else:
                if b["high"] >= stop_px:
                    out_r = -1.0; exit_px = stop_px; exit_idx = j; break
                if b["low"] <= tgt_px:
                    out_r = rr_val; exit_px = tgt_px; exit_idx = j; break
        if out_r is None:
            out_r = ((exit_px - entry_px) / r_dist) if sig == "buy" else ((entry_px - exit_px) / r_dist)

        pnl_usd = round(out_r * risk_amt, 2)
        t_open = fx.fmt_ist(dt.datetime.fromtimestamp(candles[i]["time"], dt.timezone.utc))
        t_close = fx.fmt_ist(dt.datetime.fromtimestamp(candles[exit_idx]["time"], dt.timezone.utc))
        trades.append({
            "open_ist": t_open,
            "close_ist": t_close,
            "symbol": inst["symbol"],
            "side": sig,
            "entry": fx.r_inst(entry_px, inst),
            "stop": fx.r_inst(stop_px, inst),
            "target": fx.r_inst(tgt_px, inst),
            "exit": fx.r_inst(exit_px, inst),
            "pnl_r": round(out_r, 2),
            "pnl_usd": pnl_usd,
            "outcome": "win" if pnl_usd > 0 else ("loss" if pnl_usd < 0 else "flat"),
        })
        i = exit_idx + 1

    # Compute curve & stats
    eq = float(initial_capital or 10000.0)
    peak = eq
    max_dd_usd, max_dd_pct = 0.0, 0.0
    curve = [{"idx": 0, "label": "Start", "equity": round(eq, 2), "dd_pct": 0.0}]
    wins, losses = [], []
    for k, tr in enumerate(trades, 1):
        eq += tr["pnl_usd"]
        if eq > peak:
            peak = eq
        dd = max(0.0, peak - eq)
        ddp = (dd / peak * 100.0) if peak > 0 else 0.0
        max_dd_usd = max(max_dd_usd, dd)
        max_dd_pct = max(max_dd_pct, ddp)
        curve.append({"idx": k, "label": tr["close_ist"], "equity": round(eq, 2), "dd_pct": round(-ddp, 2)})
        if tr["pnl_usd"] > 0:
            wins.append(tr["pnl_usd"])
        elif tr["pnl_usd"] < 0:
            losses.append(abs(tr["pnl_usd"]))

    cnt = len(trades)
    gw, gl = sum(wins), sum(losses)
    return {
        "symbol": inst["symbol"],
        "decimals": inst["decimals"],
        "interval": iv,
        "strategy": strategy,
        "bars_tested": n,
        "total_trades": cnt,
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": round(len(wins) / cnt * 100.0, 1) if cnt else 0.0,
        "profit_factor": round(gw / gl, 2) if gl > 0 else (9.99 if gw > 0 else 0.0),
        "expectancy_usd": round((eq - float(initial_capital)) / cnt, 2) if cnt else 0.0,
        "expectancy_r": round(sum(t["pnl_r"] for t in trades) / cnt, 3) if cnt else 0.0,
        "net_pnl_usd": round(eq - float(initial_capital), 2),
        "end_equity": round(eq, 2),
        "max_drawdown_usd": round(max_dd_usd, 2),
        "max_drawdown_pct": round(max_dd_pct, 2),
        "equity_curve": curve,
        "trades": trades[::-1][:50],
        "candles": candles[-300:],
    }
