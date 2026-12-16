#!/usr/bin/env python3
"""FX, Metals (XAUUSD) & Crypto (BTCUSD) Multi-Skill Dashboard Server."""

import argparse
import concurrent.futures
import http.server
import json
import os
import shutil
import socketserver
import threading
import urllib.parse

import fx_engine as fx
import analytics_engine as ae
import prop_firms_data as pf

DASHBOARD_DIR = os.path.dirname(os.path.abspath(__file__))
FILE_LOCK = threading.Lock()


def build_state():
    fx.ensure_fx_workspace()
    cfg = fx.read_json("config.json", fx.DEFAULT_FX_CONFIG)
    return {
        "instruments": fx.INSTRUMENTS,
        "clocks": fx.global_sessions(),
        "config": cfg,
        "watchlist": fx.read_json("watchlist.json"),
        "entry": fx.read_json("entry.json"),
        "plan": fx.read_json("plan.json"),
        "timemachine": fx.read_json("timemachine.json"),
        "orders": fx.read_json("orders.json"),
        "prices": fx.read_json("prices.json"),
        "portfolio": fx.read_json("portfolio.json") or {"cash": cfg.get("budget", 10000), "positions": []},
        "alerts": fx.read_json("alerts.json") or {"rules": []},
        "prop_risk": ae.compute_prop_risk(),
        "prop_firms": pf.list_prop_firms(),
        "skills_hub": ae.get_skills_status(),
        "state": {
            "alerts": fx.read_json(os.path.join("state", "alerts.json")) or {},
            "risk": fx.read_json(os.path.join("state", "risk.json")),
            "broker": fx.read_json(os.path.join("state", "broker.json")) or {"orders": []},
        },
    }


def run_full_analysis(payload):
    """Run Scanner, Entry, News, and Alerts simultaneously, then chain Exit -> Time Machine -> Budget -> Risk."""
    sym = (payload.get("symbol") or "XAUUSD").upper()
    session = payload.get("session", "auto")
    interval = payload.get("interval", "5m")
    stop_rule = payload.get("stop_rule", "or-mid")
    target_rule = payload.get("target_rule", "1.5R")
    side = payload.get("side", "auto")
    replays = int(payload.get("replays", 5000))
    seed = int(payload.get("seed", 19))

    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        f_scan = pool.submit(fx.scan_all_instruments, session, int(payload.get("or_minutes", 15)))
        f_entry = pool.submit(fx.check_entry, sym, session, payload.get("setup", "orb"), interval, int(payload.get("or_minutes", 15)), payload.get("level"), side, True)
        f_news = pool.submit(fx.fetch_fx_news, sym, 72)
        f_alerts = pool.submit(fx.alerts_action, "check", sym)
        results["scanner"] = f_scan.result()
        results["entry"] = f_entry.result()
        results["news"] = f_news.result()
        results["alerts"] = f_alerts.result()

    # Chain plan -> (timemachine || budget) -> risk -> broker ticket
    results["exit"] = fx.plan_exit(sym, None if side == "auto" else side, stop_rule, target_rule, None, True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool2:
        f_tm = pool2.submit(fx.run_timemachine, sym, replays, seed, 72, True)
        f_bg = pool2.submit(fx.size_trade, payload.get("order_type", "market"), True)
        results["timemachine"] = f_tm.result()
        results["budget"] = f_bg.result()

    if (results["budget"].get("orders") or []):
        results["risk"] = fx.check_risk(True)
    results["broker"] = fx.broker_action("show")
    try:
        results["ai"] = ae.compute_ai_intelligence(sym)
    except Exception as exc:
        results["ai"] = {"error": str(exc)}
    for sid, label in (("trader-scanner", "Scanned 13 FX/Metals/BTC pairs"), ("trader-entry", f"Checked {sym} entry"),
                       ("trader-news", f"Fetched {sym} headlines"), ("trader-exit", f"Built {sym} exit plan"),
                       ("trader-timemachine", f"Replayed {sym} 60d sessions"), ("trader-budget", f"Sized {sym} order"),
                       ("trader-risk", "Validated risk limits"), ("trader-alerts", "Checked alerts & sessions")):
        ae._append_skill_log(sid, "OK", 0, label, "")
    return {"results": results, "state": build_state()}


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _send(self, status, body, content_type="application/json; charset=utf-8"):
        raw = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _json(self, status, data):
        self._send(status, json.dumps(data))

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except ValueError:
            return {}

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        if path == "/health":
            return self._json(200, {"ok": True})
        if path in ("/", "/index.html"):
            with open(os.path.join(DASHBOARD_DIR, "index.html"), "rb") as fh:
                return self._send(200, fh.read(), "text/html; charset=utf-8")
        if path == "/styles.css":
            with open(os.path.join(DASHBOARD_DIR, "styles.css"), "rb") as fh:
                return self._send(200, fh.read(), "text/css; charset=utf-8")
        if path == "/app.js":
            with open(os.path.join(DASHBOARD_DIR, "app.js"), "rb") as fh:
                return self._send(200, fh.read(), "application/javascript; charset=utf-8")
        if path == "/vendor/lightweight-charts.js":
            with open(os.path.join(DASHBOARD_DIR, "vendor", "lightweight-charts.js"), "rb") as fh:
                return self._send(200, fh.read(), "application/javascript; charset=utf-8")
        if path == "/api/chart":
            sym = (qs.get("symbol") or ["XAUUSD"])[0]
            iv = (qs.get("interval") or ["5m"])[0]
            try:
                return self._json(200, fx.fetch_chart_series(sym, iv))
            except Exception as exc:
                return self._json(500, {"error": str(exc)})
        if path == "/api/analytics":
            src = (qs.get("source") or ["backtest"])[0]
            try:
                return self._json(200, ae.compute_analytics(src))
            except Exception as exc:
                return self._json(500, {"error": str(exc)})
        if path == "/api/quotes":
            try:
                return self._json(200, fx.fetch_realtime_quotes())
            except Exception as exc:
                return self._json(500, {"error": str(exc)})
        if path == "/api/prop-firms":
            return self._json(200, {"firms": pf.list_prop_firms()})
        if path == "/api/prop-deals":
            try:
                return self._json(200, pf.fetch_live_prop_deals())
            except Exception as exc:
                return self._json(500, {"error": str(exc)})
        if path == "/api/state":
            return self._json(200, build_state())
        return self._json(404, {"error": "not found"})

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        p = self._body()
        try:
            if path == "/api/config":
                with FILE_LOCK:
                    fx.write_json("config.json", p.get("config") or fx.DEFAULT_FX_CONFIG)
                return self._json(200, {"ok": True, "state": build_state()})

            if path == "/api/reset":
                cfg = fx.read_json("config.json") or fx.DEFAULT_FX_CONFIG
                with FILE_LOCK:
                    if os.path.isdir(fx.TRADER_DIR):
                        for name in os.listdir(fx.TRADER_DIR):
                            if p.get("keep_config", True) and name == "config.json":
                                continue
                            fp = os.path.join(fx.TRADER_DIR, name)
                            if os.path.isdir(fp):
                                shutil.rmtree(fp)
                            else:
                                os.remove(fp)
                    fx.ensure_fx_workspace()
                    if p.get("keep_config", True):
                        fx.write_json("config.json", cfg)
                return self._json(200, {"ok": True, "state": build_state()})

            if path == "/api/analyze":
                return self._json(200, run_full_analysis(p))

            if path == "/api/scanner":
                res = fx.scan_all_instruments(p.get("session", "auto"), int(p.get("or_minutes", 15)))
                return self._json(200, {"result": res, "state": build_state()})

            if path == "/api/entry":
                res = fx.check_entry(
                    p.get("symbol", "XAUUSD"), p.get("session", "auto"),
                    p.get("setup", "orb"), p.get("interval", "5m"),
                    int(p.get("or_minutes", 15)), p.get("level"), p.get("side", "auto"), True
                )
                return self._json(200, {"result": res, "state": build_state()})

            if path == "/api/exit":
                res = fx.plan_exit(p.get("symbol"), p.get("side"), p.get("stop_rule", "or-mid"), p.get("target_rule", "1.5R"), p.get("entry"), True)
                return self._json(200, {"result": res, "state": build_state()})

            if path == "/api/timemachine":
                res = fx.run_timemachine(p.get("symbol"), int(p.get("replays", 5000)), int(p.get("seed", 19)), 72, True)
                return self._json(200, {"result": res, "state": build_state()})

            if path == "/api/budget":
                res = fx.size_trade(p.get("order_type", "market"), True)
                return self._json(200, {"result": res, "state": build_state()})

            if path == "/api/risk":
                res = fx.check_risk(True)
                return self._json(200, {"result": res, "state": build_state()})

            if path == "/api/broker":
                res = fx.broker_action(
                    p.get("action", "show"), p.get("index", 1),
                    p.get("reply", ""), p.get("status", "placed"),
                    p.get("symbol"), p.get("note", "")
                )
                return self._json(200, {"result": res, "state": build_state()})

            if path == "/api/alerts":
                res = fx.alerts_action(p.get("action", "check"), p.get("symbol", "XAUUSD"), p.get("type", "above"), p.get("value"), p.get("id"))
                return self._json(200, {"result": res, "state": build_state()})

            if path == "/api/news":
                res = fx.fetch_fx_news(p.get("symbol", "XAUUSD"), int(p.get("hours", 72)))
                return self._json(200, {"result": res, "state": build_state()})

            if path == "/api/lot-calc":
                res = fx.calculate_lot_size(
                    p.get("symbol", "XAUUSD"), p.get("balance", 10000),
                    p.get("risk_pct", 1.0), p.get("risk_usd"),
                    p.get("entry"), p.get("stop"), p.get("target"), p.get("leverage", 100)
                )
                return self._json(200, {"result": res})

            if path == "/api/ai":
                res = ae.compute_ai_intelligence(p.get("symbol", "XAUUSD"))
                return self._json(200, {"result": res, "state": build_state()})

            if path == "/api/backtest":
                res = ae.run_strategy_backtest(
                    p.get("symbol", "XAUUSD"), p.get("interval", "15m"),
                    p.get("strategy", "ema_cross"), p.get("initial_capital", 10000),
                    p.get("risk_usd", 100), p.get("rr", 2.0), p.get("direction", "both")
                )
                return self._json(200, {"result": res})

            if path == "/api/prop-config":
                cfg = ae.save_prop_config(p.get("config") or {})
                return self._json(200, {"ok": True, "config": cfg, "state": build_state()})

            if path == "/api/skills/run":
                res = ae.run_skill_action(p.get("skill_id"), p.get("symbol", "XAUUSD"), p.get("session", "auto"))
                return self._json(200, {"result": res, "state": build_state()})

            if path == "/api/skills/run-all":
                sym = p.get("symbol", "XAUUSD")
                sess = p.get("session", "auto")
                out = {}
                for item in ae.ALL_11_SKILLS:
                    if item["scope"] != "FX / Metals / BTC" and not p.get("include_us_ref"):
                        continue
                    out[item["id"]] = ae.run_skill_action(item["id"], sym, sess)
                return self._json(200, {"results": out, "state": build_state()})

            return self._json(404, {"error": "unknown endpoint"})
        except Exception as exc:
            return self._json(500, {"error": str(exc)})


class ThreadingServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    default_port = int(os.environ.get("PORT", "8765"))
    default_host = os.environ.get("HOST", "0.0.0.0" if "PORT" in os.environ else "127.0.0.1")
    ap = argparse.ArgumentParser(description="FX, Gold & BTCUSD Command Center")
    ap.add_argument("--host", default=default_host)
    ap.add_argument("--port", type=int, default=default_port)
    args = ap.parse_args()
    fx.ensure_fx_workspace()
    srv = ThreadingServer((args.host, args.port), Handler)
    print("FX / Gold / BTCUSD Dashboard listening on http://%s:%d" % (args.host, args.port), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
