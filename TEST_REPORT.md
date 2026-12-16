# Day Trader Skill Pack — Installation & Test Report

**Source Repository:** https://github.com/jakeschincariol/day-trader-skill (`v2.0.0`, MIT)  
**Test Date:** 2026-12-16  
**Environment:** Windows, Python `3.13.3` (standard library only; zero `pip` dependencies)  
**Overall Result:** **PASS** — All 11 skills installed cleanly; **315 / 315** offline unit tests passed (`18.832s`); all 11 skill CLIs passed end-to-end and individual functional tests; read-only live endpoint checks succeeded for Yahoo Finance, Nasdaq Trader, and the U.S. House Clerk.

---

## 1. Installation Summary

All 11 skills were installed via `npx --yes skills add jakeschincariol/day-trader-skill -a antigravity -y` (project-local) and `-g` (global):

- **Project-local skills:** [D:/Projects/Day-Trader-Skills/.agents/skills/](file:///D:/Projects/Day-Trader-Skills/.agents/skills) (`11` skill folders)
- **Global Antigravity skills:** [C:/Users/khush/.gemini/config/skills/](file:///C:/Users/khush/.gemini/config/skills) (`11` skill folders)
- **Reference clone (with `tests/` & fixtures):** [D:/Projects/Day-Trader-Skills/repo/](file:///D:/Projects/Day-Trader-Skills/repo)

### Security Risk Assessments (reported by `skills` CLI)

| Skill | Gen | Socket | Snyk |
| --- | --- | --- | --- |
| `trader-alerts` | Safe | 0 alerts | Med Risk (2 issues) |
| `trader-analyst` | Safe | 0 alerts | Low Risk |
| `trader-broker` | Safe | 0 alerts | Med Risk (1 issue) |
| `trader-budget` | Safe | 0 alerts | Med Risk (1 issue) |
| `trader-entry` | Safe | 0 alerts | Low Risk |
| `trader-exit` | Safe | 0 alerts | Low Risk |
| `trader-news` | Safe | 0 alerts | Med Risk (1 issue) |
| `trader-pelosi` | Safe | 0 alerts | Med Risk (1 issue) |
| `trader-risk` | Safe | 0 alerts | Low Risk |
| `trader-scanner` | Safe | 0 alerts | Low Risk |
| `trader-timemachine` | Safe | 0 alerts | Low Risk |

---

## 2. Unit Test Suite Summary

Command: `python -m unittest discover -s tests -v` (in [repo/](file:///D:/Projects/Day-Trader-Skills/repo))  
**Total:** `Ran 315 tests in 18.832s — OK`

| Module | Skill / Scope | Tests | Duration | Status |
| --- | --- | ---: | ---: | --- |
| [test_repo.py](file:///D:/Projects/Day-Trader-Skills/repo/tests/test_repo.py) | Pack structure, Python 3.8+ compatibility, safety rules | 11 | 0.084s | OK |
| [test_scanner.py](file:///D:/Projects/Day-Trader-Skills/repo/tests/test_scanner.py) | `trader-scanner` | 36 | 0.522s | OK |
| [test_news.py](file:///D:/Projects/Day-Trader-Skills/repo/tests/test_news.py) | `trader-news` | 17 | 0.063s | OK |
| [test_entry.py](file:///D:/Projects/Day-Trader-Skills/repo/tests/test_entry.py) | `trader-entry` | 39 | 0.139s | OK |
| [test_exit.py](file:///D:/Projects/Day-Trader-Skills/repo/tests/test_exit.py) | `trader-exit` | 14 | 0.083s | OK |
| [test_timemachine.py](file:///D:/Projects/Day-Trader-Skills/repo/tests/test_timemachine.py) | `trader-timemachine` | 47 | 14.507s | OK |
| [test_budget.py](file:///D:/Projects/Day-Trader-Skills/repo/tests/test_budget.py) | `trader-budget` | 31 | 0.065s | OK |
| [test_risk.py](file:///D:/Projects/Day-Trader-Skills/repo/tests/test_risk.py) | `trader-risk` | 43 | 0.118s | OK |
| [test_broker.py](file:///D:/Projects/Day-Trader-Skills/repo/tests/test_broker.py) | `trader-broker` | 18 | 0.517s | OK |
| [test_alerts.py](file:///D:/Projects/Day-Trader-Skills/repo/tests/test_alerts.py) | `trader-alerts` | 30 | 0.379s | OK |
| [test_analyst.py](file:///D:/Projects/Day-Trader-Skills/repo/tests/test_analyst.py) | `trader-analyst` | 13 | 0.034s | OK |
| [test_pelosi.py](file:///D:/Projects/Day-Trader-Skills/repo/tests/test_pelosi.py) | `trader-pelosi` | 16 | 0.190s | OK |

---

## 3. Individual Skill Verification (1–11)

All 11 installed skill scripts under [D:/Projects/Day-Trader-Skills/.agents/skills/](file:///D:/Projects/Day-Trader-Skills/.agents/skills) were executed directly against the repository's deterministic `2026-10-19` / `2026-10-13` / `2026-08-21` fixtures in an isolated scratch workspace, and read-only live checks were run for public non-SEC endpoints.

### 1. `trader-scanner`
- **Files:** [SKILL.md](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-scanner/SKILL.md), [scan.py](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-scanner/scan.py)
- **Unit Tests:** `36 / 36` passed (`0.522s`)
- **Offline CLI Tests:**
  - `scan.py universe --offline .../symdir`: Parsed `36` rows, kept `17` US-listed common stocks/ADRs, wrote `trader/universe.txt`.
  - `scan.py daily --offline .../daily-spark-2026-10-19.json --now "2026-10-19 08:30" --min-price 0`: Scanned `12` liquid charts out of `19`, identified `8` hits (`BAC`, `XOM`, `JPM`, `KO`, `CCL`, `RIVN`, `F`, `PLUG`), wrote `trader/watchlist.json`.
  - `scan.py orb --offline .../wall5m-2026-10-19.json.gz --now "2026-10-19 10:15" --min-price 0`: Fetched `233` of `234` charts (`231` usable), confirmed `95` candidates, found `42` ORB hits including `TSLA` at `10:15 AM` (`$364.18`, range `354.47` to `362.18`, `+0.55%` over).
- **Live Endpoint Check:** `scan.py universe` downloaded live Nasdaq Trader files (`2026-12-16 03:01 ET`): `13,325` rows -> kept `5,905` common stocks/ordinary shares/ADRs.
- **Status:** **PASS**

### 2. `trader-news`
- **Files:** [SKILL.md](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-news/SKILL.md), [news.py](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-news/news.py)
- **Unit Tests:** `17 / 17` passed (`0.063s`)
- **Offline CLI Tests:**
  - `news.py --tickers TSLA AAPL KO --all --hours 72 --offline .../trader-news --now "2026-10-19 14:15"`: Reported `TSLA 366.48 +3.31% vs yesterday's close 354.72 at 10:52 ET MOVING`, plus `16` tagged TSLA headlines in NY time (`earnings`, `deal`, `macro`).
  - `news.py --tickers AAPL KO --all --hours 1000 --offline .../trader-news --now "2026-10-19 14:15"`: Displayed `10` AAPL/KO headlines with `legal`, `capital`, `people`, `earnings` tags. (Note: `--now` in `news.py` is UTC-based, e.g. `14:15` UTC = `10:15 ET`).
- **Live Endpoint Check:** `news.py --tickers TSLA --no-sec --hours 24` fetched live Yahoo RSS headlines (`15` items) and live quote (`$366.18 +1.00% vs yesterday's close 362.57`).
- **Status:** **PASS**

### 3. `trader-entry`
- **Files:** [SKILL.md](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-entry/SKILL.md), [entry.py](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-entry/entry.py)
- **Unit Tests:** `39 / 39` passed (`0.139s`)
- **Offline CLI Tests:**
  - `entry.py check TSLA --offline .../TSLA-2026-10-19-5m.json --now "2026-10-19 10:12"`: Correctly returned `WAITING` (`last close $361.68` on `10:05` bar, noting the `10:10` bar is still forming).
  - `entry.py check TSLA --offline .../TSLA-2026-10-19-5m.json --now "2026-10-19 10:15" --write`: Correctly returned `TRIGGERED 10:15 AM at $364.18` (bar `8`, `+0.55%` above `$362.18` range high) and wrote `trader/entry.json`.
- **Live Endpoint Check:** `entry.py check TSLA` at `2026-12-16 04:12 ET` correctly returned `NOT OPEN YET the NYSE opens at 9:30 and the 15-minute range is set at 9:45.`
- **Status:** **PASS**

### 4. `trader-exit`
- **Files:** [SKILL.md](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-exit/SKILL.md), [exit.py](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-exit/exit.py)
- **Unit Tests:** `14 / 14` passed (`0.083s`)
- **Offline CLI Tests:**
  - `exit.py plan --stop or-mid --target 1R --now "2026-10-19 10:15" --write`: Computed Entry `$364.18`, Stop `$358.32` (range midpoint `$358.325` rounded down), Target `$370.04` (`1R`), Risk `$5.86/share` (`1.61%`), Reward:risk `1.0`, Flat by `15:55 ET`, and wrote `trader/plan.json`.
  - `exit.py show`: Displayed the saved plan accurately and warned that the plan date (`2026-10-19`) differs from today (`2026-12-16`).
- **Status:** **PASS**

### 5. `trader-timemachine`
- **Files:** [SKILL.md](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-timemachine/SKILL.md), [timemachine.py](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-timemachine/timemachine.py)
- **Unit Tests:** `47 / 47` passed (`14.507s`)
- **Offline CLI Tests:**
  - `timemachine.py run --offline .../TSLA-60d5m.json.gz --now "2026-10-19 10:15" --write`: Ran `10,000` replays (seed `19`) across `59` full prior sessions (`2026-07-27` to `2026-10-16`): `target first 29.4 %`, `stop first 25.5 %`, `neither 45.1 %`, `green 51.7 %`, median close `364.36` (`90%` range `355.54` to `373.54`), Average R `+0.034`. Historical rule replay: `33` triggers (`13` target, `15` stop, `5` neither, Avg R `-0.062`). Verdict: `Close to a coin flip: target first 29.4 % vs stop first 25.5 %.` Wrote `trader/timemachine.json`.
  - `timemachine.py chart --from`: Rendered the ASCII fan chart (`2,000` replay paths) cleanly.
- **Status:** **PASS**

### 6. `trader-budget`
- **Files:** [SKILL.md](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-budget/SKILL.md), [size.py](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-budget/size.py), [config.example.json](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-budget/config.example.json), [targets.example.json](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-budget/targets.example.json)
- **Unit Tests:** `31 / 31` passed (`0.065s`)
- **Offline CLI Tests:**
  - `size.py --now "2026-10-19 10:15" --write` (using `config.example.json`: `$5,000` budget, `10%` cash buffer, `$50` max loss): Evaluated all 4 limits (`max loss` bound at `8` shares vs `10` position cap, `10` max order, `12` cash), sized `8` shares (`$2,913.44`, max loss `$46.88`), and wrote 1 bracket order to `trader/orders.json`.
- **Status:** **PASS**

### 7. `trader-risk`
- **Files:** [SKILL.md](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-risk/SKILL.md), [check.py](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-risk/check.py)
- **Unit Tests:** `43 / 43` passed (`0.118s`)
- **CLI & Safety-Gate Tests:**
  - Entry check (`check.py --now "2026-10-19 10:15"`): Printed `PASS #1 buy TSLA 8 shares, entry`, remaining cash `$2,086.56 (paper account)`, and recorded the order fingerprint in `trader/state/risk.json`.
  - Exit check (`check.py --now "2026-10-19 15:55"` after `flatten`): Printed `PASS #1 sell TSLA 8 shares, exit` even after the `15:30` entry cutoff because exits are never blocked by entry-window limits.
  - Negative check (edited to `9` shares after `1` trade placed): Printed `BLOCK` for both `loss` (`9 x 5.86 = $52.74 > $50`) and `duplicate` same-day buy.
- **Status:** **PASS**

### 8. `trader-broker`
- **Files:** [SKILL.md](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-broker/SKILL.md), [ticket.py](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-broker/ticket.py), [claude_desktop_config.example.json](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-broker/claude_desktop_config.example.json)
- **Unit Tests:** `18 / 18` passed (`0.517s`)
- **CLI & Safety-Gate Tests:**
  - `ticket.py show`: Displayed `ORDER 1 of 1, PAPER account, Alpaca`, `READY: trader-risk PASS`, and exact `place_stock_order` JSON (stripping `why` and `plan`).
  - Negative approval check (`ticket.py approve --index 1 --reply "sure go ahead"`): Refused with `Not recorded: only a reply that starts with "yes" counts (not ok, sure, go, do it).`
  - Blocked-order check (`ticket.py approve` when blocked by `trader-risk`): Refused with `order 1 is not ready: BLOCKED by trader-risk`.
  - Explicit approval + fill + flatten lifecycle (`approve --reply "yes"` -> `result --status placed` -> `flatten --symbol TSLA --qty 8` -> `risk` -> `approve` -> `result` -> `log`): Logged both entry and exit fills accurately in `trader/state/broker.json` and `trader/portfolio.json`.
  - Note: No brokerage MCP server is configured in this environment, so `ticket.py` was tested offline up to the `place_stock_order` payload handoff (no live/paper broker order was sent).
- **Status:** **PASS**

### 9. `trader-alerts`
- **Files:** [SKILL.md](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-alerts/SKILL.md), [alerts.py](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-alerts/alerts.py), [alerts.example.json](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-alerts/alerts.example.json)
- **Unit Tests:** `30 / 30` passed (`0.379s`)
- **Offline CLI Tests:**
  - `alerts.py clock --now "2026-10-19 10:15"`: Reported `NYSE OPEN, regular session` (`09:30 to 16:00`).
  - `alerts.py add --from-plan` & `alerts.py list`: Created `tsla-plan-stop` (`358.32`), `tsla-plan-target` (`370.04`), and `tsla-flat-by` (`15:55`, `before_close: true`).
  - `alerts.py check --offline .../trader-alerts --now "2026-10-19 10:53"`: Reported `Nothing hit. 3 rule(s) watched today, TSLA $366.48.`
  - `alerts.py check --offline .../trader-alerts --now "2026-10-19 15:55"`: Fired `ALERT Flat by close: it is 15:55 New York...`.
- **Live Endpoint Check:** `alerts.py clock` and `alerts.py quote TSLA` returned `NYSE closed, before the open` (`2026-12-16 04:12 NY`) and `TSLA $366.18 (+1.00% vs prev close $362.57) [yahoo]`.
- **Status:** **PASS**

### 10. `trader-analyst`
- **Files:** [SKILL.md](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-analyst/SKILL.md), [facts.py](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-analyst/facts.py), [metrics.example.json](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-analyst/metrics.example.json)
- **Unit Tests:** `13 / 13` passed (`0.034s`)
- **Offline CLI Tests:**
  - `facts.py AAPL --offline .../trader-analyst --user-agent "Skill Tester tester@example.org"`: Output 6 quarters (`Q2 2025` through `Q3 2026`, including derived `Q4 2025`), TTM revenue `$466,823M`, net income `$128,930M`, diluted EPS `$8.71`, margin deltas, and latest `10-Q` / `8-K` EDGAR links.
  - `facts.py KO --offline .../trader-analyst`: Correctly detected lagging SEC XBRL facts (`2026-04-03`) relative to a newer filed `10-Q` (`2026-07-03`, filed `2026-07-29`) and printed the direct `NOTE` with link.
  - Live SEC EDGAR was not queried because SEC requires the user's own real name and email in `SEC_USER_AGENT` / `trader/config.json`.
- **Status:** **PASS** (offline + unit suite)

### 11. `trader-pelosi`
- **Files:** [SKILL.md](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-pelosi/SKILL.md), [ptr.py](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-pelosi/ptr.py)
- **Unit Tests:** `16 / 16` passed (`0.190s`)
- **Offline CLI Tests:**
  - `ptr.py index --member pelosi --offline .../2026FD.zip`: Listed all 4 fixture PTRs (`20035553`, `20035143`, `20034836`, `20033725`).
  - `ptr.py parse .../ptr-20035143.txt --filed 2026-08-21`: Parsed all 7 transactions (`BE` shares & call options, `INTC` shares & call options, `REOF XXV, LLC`), owner (`spouse`), amount ranges, and disclosure delays (`24`–`28` days), with the STOCK Act public-disclosure disclaimer.
- **Live Endpoint Check:** `ptr.py index --member pelosi` fetched the live `2026FD.zip` from `disclosures-clerk.house.gov` and returned `6` PTRs filed in `2026` through `2026-12-11` (`doc 20037991`).
- **Environment Note:** `pdftotext` (Poppler) is not installed on this machine. `ptr.py fetch` can still download PTR PDFs locally (and Antigravity can read saved PDFs directly), while `ptr.py parse` requires extracted text unless `pdftotext` is added to `PATH`.
- **Status:** **PASS**

---

## 4. Environment Notes & Next Steps for Live Use

1. **SEC User-Agent (`trader-news` & `trader-analyst`):** Before running live SEC EDGAR lookups, create `trader/config.json` from [config.example.json](file:///D:/Projects/Day-Trader-Skills/.agents/skills/trader-budget/config.example.json) and set `"sec_user_agent": "Your Name your@email.com"`, or set the `SEC_USER_AGENT` environment variable.
2. **Broker Setup (`trader-broker`):** Only needed if you want to send orders to Alpaca (paper trading by default via `alpaca-mcp-server`) or Interactive Brokers. Keep `place_stock_order` set to **Needs approval** and `"paper": true`.
3. **Optional Poppler (`trader-pelosi`):** Install `pdftotext` if you want `ptr.py fetch` to parse downloaded PDFs automatically from the CLI.
