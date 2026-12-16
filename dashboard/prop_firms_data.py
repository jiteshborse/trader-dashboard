#!/usr/bin/env python3
"""Top 30 Prop Firms Rules & Regulations Catalog + Live Deals/Promotions Monitor."""

import datetime as dt
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import fx_engine as fx

UA = "Mozilla/5.0 (compatible; fx-prop-monitor/2.0)"

# 30 Top Prop Firms across CFD/FX/Indices/Metals/Crypto and Futures
# Each firm lists supported programs (1-Step, 2-Step, 3-Step, Instant, etc.),
# account sizes, and strict rules & regulations.
TOP_30_PROP_FIRMS = [
    {
        "id": "ftmo", "name": "FTMO", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "Standard 2-Step", "sizes": [10000, 25000, 50000, 100000, 200000], "p1_target_pct": 10.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance/Equity Reset 00:00 CE(S)T", "max_dd_pct": 10.0, "max_dd_type": "Static (Initial Balance)", "min_days": 4, "time_limit": "Unlimited", "split": "80% (90% Scaling)", "leverage": "1:100 (Swing 1:30)", "stop_required": False, "news_rule": "Restricted ±2 min (Standard); Allowed on Swing", "weekend_rule": "Closed on Standard; Allowed on Swing", "ea_bots": "Allowed (No HFT/Latency arb)", "consistency": "None", "payout": "14 days (Bi-weekly)"},
            {"type": "2-Step", "name": "Swing 2-Step",    "sizes": [10000, 25000, 50000, 100000, 200000], "p1_target_pct": 10.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance/Equity Reset", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 4, "time_limit": "Unlimited", "split": "80%–90%", "leverage": "1:30", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
        ],
    },
    {
        "id": "fundingpips", "name": "FundingPips", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "Standard 2-Step", "sizes": [5000, 10000, 25000, 50000, 100000], "p1_target_pct": 8.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance-based", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 3, "time_limit": "Unlimited", "split": "80%–100%", "leverage": "1:100", "stop_required": False, "news_rule": "Restricted ±2 min on funded", "weekend_rule": "Allowed (Pro/Std)", "ea_bots": "Allowed", "consistency": "None (Std)", "payout": "Tuesday / Weekly"},
            {"type": "1-Step", "name": "1-Step Evaluation", "sizes": [5000, 10000, 25000, 50000, 100000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Equity-based", "max_dd_pct": 6.0, "max_dd_type": "Trailing (locks at start)", "min_days": 3, "time_limit": "Unlimited", "split": "80%–90%", "leverage": "1:50", "stop_required": False, "news_rule": "Restricted ±2 min", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "Bi-weekly"},
            {"type": "Instant", "name": "Zero (Instant)", "sizes": [5000, 10000, 25000, 50000, 100000], "p1_target_pct": 0.0, "p2_target_pct": 0.0, "daily_dd_pct": 3.0, "daily_dd_type": "Equity-based", "max_dd_pct": 5.0, "max_dd_type": "Trailing", "min_days": 5, "time_limit": "Unlimited", "split": "95%", "leverage": "1:50", "stop_required": False, "news_rule": "Restricted ±5 min", "weekend_rule": "Allowed", "ea_bots": "Manual only", "consistency": "15% daily profit cap", "payout": "Bi-weekly"},
        ],
    },
    {
        "id": "fundednext", "name": "FundedNext", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "Stellar 2-Step", "sizes": [6000, 15000, 25000, 50000, 100000, 200000], "p1_target_pct": 8.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance-based", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 5, "time_limit": "Unlimited", "split": "80% (+15% Eval Share)", "leverage": "1:100", "stop_required": False, "news_rule": "Allowed (50% profit cap in news)", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "Bi-weekly"},
            {"type": "1-Step", "name": "Stellar 1-Step", "sizes": [6000, 15000, 25000, 50000, 100000, 200000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 3.0, "daily_dd_type": "Balance-based", "max_dd_pct": 6.0, "max_dd_type": "Static", "min_days": 2, "time_limit": "Unlimited", "split": "80%–95%", "leverage": "1:30", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "5 business days"},
            {"type": "Instant", "name": "Stellar Instant", "sizes": [5000, 10000, 20000], "p1_target_pct": 0.0, "p2_target_pct": 0.0, "daily_dd_pct": 3.0, "daily_dd_type": "Equity-based", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 5, "time_limit": "Unlimited", "split": "70%–80%", "leverage": "1:30", "stop_required": False, "news_rule": "Restricted", "weekend_rule": "Allowed", "ea_bots": "No", "consistency": "20% rule", "payout": "On-demand"},
        ],
    },
    {
        "id": "the5ers", "name": "The5ers", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "High Stakes 2-Step", "sizes": [5000, 10000, 20000, 60000, 100000], "p1_target_pct": 8.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance/Equity", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 3, "time_limit": "Unlimited", "split": "80%–100%", "leverage": "1:100", "stop_required": False, "news_rule": "Restricted ±2 min", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
            {"type": "3-Step", "name": "Bootcamp (3-Step)", "sizes": [25000, 100000, 250000], "p1_target_pct": 6.0, "p2_target_pct": 6.0, "daily_dd_pct": 3.0, "daily_dd_type": "Max 3% daily stop", "max_dd_pct": 5.0, "max_dd_type": "Static (Funded)", "min_days": 0, "time_limit": "Unlimited", "split": "80%–100%", "leverage": "1:10", "stop_required": True, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
            {"type": "Instant", "name": "Hyper Growth (Instant)", "sizes": [5000, 10000, 20000, 40000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 3.0, "daily_dd_type": "Pause daily", "max_dd_pct": 6.0, "max_dd_type": "Static Stop-Out", "min_days": 0, "time_limit": "Unlimited", "split": "50%–100%", "leverage": "1:30", "stop_required": True, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
        ],
    },
    {
        "id": "e8markets", "name": "E8 Markets", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "1-Step", "name": "E8 One", "sizes": [5000, 10000, 25000, 50000, 100000, 250000, 500000], "p1_target_pct": 9.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Dynamic Equity", "max_dd_pct": 6.0, "max_dd_type": "Trailing EOD", "min_days": 0, "time_limit": "Unlimited", "split": "80%–100%", "leverage": "1:50", "stop_required": False, "news_rule": "Allowed (Eval); Restricted funded", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "40% Best Day", "payout": "8 days"},
            {"type": "2-Step", "name": "E8 Classic 2-Step", "sizes": [10000, 25000, 50000, 100000, 200000], "p1_target_pct": 8.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance/Equity", "max_dd_pct": 8.0, "max_dd_type": "Static", "min_days": 0, "time_limit": "Unlimited", "split": "80%", "leverage": "1:50", "stop_required": False, "news_rule": "Restricted ±2 min", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "40% Best Day", "payout": "14 days"},
        ],
    },
    {
        "id": "alphacapital", "name": "Alpha Capital Group", "category": "CFD / FX / Metals / Indices",
        "programs": [
            {"type": "2-Step", "name": "Alpha Pro 2-Step", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 8.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance-based", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 3, "time_limit": "Unlimited", "split": "80%", "leverage": "1:100", "stop_required": False, "news_rule": "Restricted ±2 min", "weekend_rule": "Allowed", "ea_bots": "Allowed (Approved)", "consistency": "None (Pro)", "payout": "Bi-weekly"},
            {"type": "1-Step", "name": "Alpha One", "sizes": [5000, 10000, 25000, 50000, 100000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Equity-based", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 1, "time_limit": "Unlimited", "split": "80%", "leverage": "1:30", "stop_required": False, "news_rule": "Restricted ±2 min", "weekend_rule": "Closed", "ea_bots": "No", "consistency": "40% Best Day", "payout": "Bi-weekly"},
        ],
    },
    {
        "id": "fxify", "name": "FXIFY", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "2-Step Classic", "sizes": [5000, 10000, 25000, 50000, 100000, 200000, 400000], "p1_target_pct": 10.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance/Equity", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 0, "time_limit": "Unlimited", "split": "80% (90% Add-on)", "leverage": "1:30 (1:50 Add-on)", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "On-demand / Bi-weekly"},
            {"type": "1-Step", "name": "1-Step", "sizes": [5000, 10000, 25000, 50000, 100000, 200000, 400000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 3.0, "daily_dd_type": "Equity-based", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 0, "time_limit": "Unlimited", "split": "80%–90%", "leverage": "1:30", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "On-demand"},
            {"type": "Instant", "name": "Instant Funding", "sizes": [1000, 2500, 5000, 10000, 25000, 50000], "p1_target_pct": 0.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Equity", "max_dd_pct": 8.0, "max_dd_type": "Trailing", "min_days": 5, "time_limit": "Unlimited", "split": "70%–90%", "leverage": "1:30", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "20% Best Day", "payout": "Bi-weekly"},
        ],
    },
    {
        "id": "blueberry", "name": "Blueberry Funded", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "2-Step Challenge", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 10.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Equity-based", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 3, "time_limit": "Unlimited", "split": "80%–90%", "leverage": "1:50 (1:30 Ind)", "stop_required": False, "news_rule": "Restricted ±2 min", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
            {"type": "1-Step", "name": "1-Step Challenge", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Equity-based", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 3, "time_limit": "Unlimited", "split": "80%", "leverage": "1:30", "stop_required": False, "news_rule": "Restricted ±2 min", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
        ],
    },
    {
        "id": "blueguardian", "name": "Blue Guardian", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "Unlimited 2-Step", "sizes": [10000, 25000, 50000, 100000, 200000], "p1_target_pct": 8.0, "p2_target_pct": 4.0, "daily_dd_pct": 4.0, "daily_dd_type": "Equity-based", "max_dd_pct": 8.0, "max_dd_type": "Static", "min_days": 5, "time_limit": "Unlimited", "split": "85%", "leverage": "1:50", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
            {"type": "1-Step", "name": "1-Step Guardian", "sizes": [10000, 25000, 50000, 100000, 200000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Equity-based", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 5, "time_limit": "Unlimited", "split": "85%", "leverage": "1:30", "stop_required": False, "news_rule": "Restricted", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
        ],
    },
    {
        "id": "maven", "name": "Maven Trading", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "2-Step Evaluation", "sizes": [5000, 10000, 20000, 50000, 100000], "p1_target_pct": 8.0, "p2_target_pct": 5.0, "daily_dd_pct": 4.0, "daily_dd_type": "Equity-based", "max_dd_pct": 8.0, "max_dd_type": "Static", "min_days": 0, "time_limit": "Unlimited", "split": "80%", "leverage": "1:50", "stop_required": False, "news_rule": "Restricted ±2 min", "weekend_rule": "Allowed", "ea_bots": "Manual / Own EA", "consistency": "None", "payout": "10 business days"},
            {"type": "1-Step", "name": "1-Step Evaluation", "sizes": [5000, 10000, 20000, 50000, 100000], "p1_target_pct": 8.0, "p2_target_pct": 0.0, "daily_dd_pct": 3.0, "daily_dd_type": "Equity-based", "max_dd_pct": 5.0, "max_dd_type": "Trailing", "min_days": 0, "time_limit": "Unlimited", "split": "80%", "leverage": "1:50", "stop_required": False, "news_rule": "Restricted ±2 min", "weekend_rule": "Allowed", "ea_bots": "Manual", "consistency": "20% rule", "payout": "10 business days"},
            {"type": "Instant", "name": "Mini Instant", "sizes": [2000, 5000, 10000], "p1_target_pct": 0.0, "p2_target_pct": 0.0, "daily_dd_pct": 2.0, "daily_dd_type": "Trailing", "max_dd_pct": 3.0, "max_dd_type": "Trailing", "min_days": 3, "time_limit": "Unlimited", "split": "80%", "leverage": "1:30", "stop_required": False, "news_rule": "Restricted", "weekend_rule": "Closed", "ea_bots": "No", "consistency": "20% rule", "payout": "10 days"},
        ],
    },
    {
        "id": "goatfunded", "name": "Goat Funded Trader", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "2-Step Standard", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 8.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance/Equity", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 3, "time_limit": "Unlimited", "split": "80%–100%", "leverage": "1:100", "stop_required": False, "news_rule": "Restricted ±2 min funded", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
            {"type": "1-Step", "name": "1-Step Challenge", "sizes": [5000, 10000, 25000, 50000, 100000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Equity", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 3, "time_limit": "Unlimited", "split": "80%", "leverage": "1:50", "stop_required": False, "news_rule": "Restricted", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
            {"type": "Instant", "name": "Instant Goat", "sizes": [2500, 5000, 10000, 25000, 50000], "p1_target_pct": 0.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Equity", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 5, "time_limit": "Unlimited", "split": "65%–95%", "leverage": "1:30", "stop_required": False, "news_rule": "Restricted", "weekend_rule": "Allowed", "ea_bots": "No", "consistency": "20% rule", "payout": "14 days"},
        ],
    },
    {
        "id": "brightfunded", "name": "BrightFunded", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "2-Step Challenge", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 8.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance/Equity", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 5, "time_limit": "Unlimited", "split": "80%–100%", "leverage": "1:100", "stop_required": False, "news_rule": "Allowed (Eval); ±5 min funded", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "Weekly / Bi-weekly"},
        ],
    },
    {
        "id": "thinkcapital", "name": "ThinkCapital", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "Dual Step", "sizes": [5000, 10000, 25000, 50000, 100000], "p1_target_pct": 8.0, "p2_target_pct": 5.0, "daily_dd_pct": 4.0, "daily_dd_type": "Balance/Equity", "max_dd_pct": 8.0, "max_dd_type": "Static", "min_days": 3, "time_limit": "Unlimited", "split": "80%–90%", "leverage": "1:100", "stop_required": False, "news_rule": "Restricted ±2 min", "weekend_rule": "Allowed (Add-on)", "ea_bots": "Allowed", "consistency": "None", "payout": "Bi-weekly"},
            {"type": "1-Step", "name": "Lightning 1-Step", "sizes": [5000, 10000, 25000, 50000, 100000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 3.0, "daily_dd_type": "Equity", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 3, "time_limit": "Unlimited", "split": "80%", "leverage": "1:30", "stop_required": False, "news_rule": "Restricted", "weekend_rule": "Closed", "ea_bots": "No", "consistency": "None", "payout": "Bi-weekly"},
        ],
    },
    {
        "id": "dnafunded", "name": "DNA Funded", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "2-Step Challenge", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 10.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance/Equity", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 3, "time_limit": "Unlimited", "split": "80% (90% Add-on)", "leverage": "1:50", "stop_required": False, "news_rule": "Restricted ±10 min", "weekend_rule": "Allowed", "ea_bots": "No", "consistency": "40% rule (Rapid)", "payout": "14 days"},
            {"type": "1-Step", "name": "1-Step Challenge", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Equity", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 3, "time_limit": "Unlimited", "split": "80%", "leverage": "1:30", "stop_required": False, "news_rule": "Restricted ±10 min", "weekend_rule": "Allowed", "ea_bots": "No", "consistency": "None", "payout": "14 days"},
        ],
    },
    {
        "id": "holaprime", "name": "Hola Prime", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "2-Step Prime", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 8.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance/Equity", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 2, "time_limit": "Unlimited", "split": "80%–95%", "leverage": "1:100", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "1-Hour Payout"},
            {"type": "1-Step", "name": "1-Step Prime", "sizes": [5000, 10000, 25000, 50000, 100000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 3.0, "daily_dd_type": "Equity", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 2, "time_limit": "Unlimited", "split": "80%–95%", "leverage": "1:50", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "1-Hour Payout"},
        ],
    },
    {
        "id": "finotive", "name": "Finotive Funding", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "Standard 2-Step", "sizes": [2500, 5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 7.5, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Equity", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 0, "time_limit": "Unlimited", "split": "75%–95%", "leverage": "1:100", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "Weekly"},
            {"type": "1-Step", "name": "1-Step Challenge", "sizes": [5000, 10000, 25000, 50000, 100000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Equity", "max_dd_pct": 8.0, "max_dd_type": "Static", "min_days": 0, "time_limit": "Unlimited", "split": "75%–95%", "leverage": "1:100", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "Weekly"},
            {"type": "Instant", "name": "Instant Funding", "sizes": [2500, 5000, 10000, 25000, 50000], "p1_target_pct": 0.0, "p2_target_pct": 0.0, "daily_dd_pct": 5.0, "daily_dd_type": "Equity", "max_dd_pct": 8.0, "max_dd_type": "Static", "min_days": 0, "time_limit": "Unlimited", "split": "55%–75%", "leverage": "1:100", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "Weekly"},
        ],
    },
    {
        "id": "audacity", "name": "Audacity Capital", "category": "CFD / FX / Metals / Indices",
        "programs": [
            {"type": "2-Step", "name": "Ability Challenge", "sizes": [15000, 30000, 60000, 120000, 240000], "p1_target_pct": 10.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance/Equity", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 4, "time_limit": "Unlimited", "split": "85%", "leverage": "1:100", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
            {"type": "Instant", "name": "Funded Trader Program", "sizes": [15000, 30000, 60000, 120000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 0.0, "daily_dd_type": "No Daily DD", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 0, "time_limit": "Unlimited", "split": "50%–75%", "leverage": "1:30", "stop_required": True, "news_rule": "Restricted", "weekend_rule": "Closed", "ea_bots": "No", "consistency": "Lot cap", "payout": "On 10% gain"},
        ],
    },
    {
        "id": "cti", "name": "City Traders Imperium (CTI)", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "2-Step Challenge", "sizes": [2500, 5000, 10000, 25000, 50000, 100000], "p1_target_pct": 10.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Equity", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 3, "time_limit": "Unlimited", "split": "80%–100%", "leverage": "1:30", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "Bi-weekly"},
            {"type": "1-Step", "name": "1-Step Challenge", "sizes": [2500, 5000, 10000, 25000, 50000, 100000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 3.0, "daily_dd_type": "Equity", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 3, "time_limit": "Unlimited", "split": "80%–100%", "leverage": "1:30", "stop_required": True, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "Bi-weekly"},
            {"type": "Instant", "name": "Direct Funding", "sizes": [5000, 10000, 20000, 40000, 80000], "p1_target_pct": 0.0, "p2_target_pct": 0.0, "daily_dd_pct": 0.0, "daily_dd_type": "No Daily DD", "max_dd_pct": 6.0, "max_dd_type": "Static", "min_days": 5, "time_limit": "Unlimited", "split": "70%–100%", "leverage": "1:30", "stop_required": True, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "Bi-weekly"},
        ],
    },
    {
        "id": "funderpro", "name": "FunderPro", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "Regular 2-Step", "sizes": [5000, 10000, 25000, 50000, 100000, 150000, 200000], "p1_target_pct": 10.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance-based", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 0, "time_limit": "Unlimited", "split": "80%–90%", "leverage": "1:100", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "45% Best Day (Funded)", "payout": "Daily ($100 min)"},
            {"type": "1-Step", "name": "One-Phase", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Equity", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 0, "time_limit": "Unlimited", "split": "80%", "leverage": "1:50", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "45% Best Day", "payout": "Daily"},
        ],
    },
    {
        "id": "instantfunding", "name": "Instant Funding", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "Instant", "name": "Instant Account", "sizes": [625, 1250, 2500, 5000, 10000, 20000, 40000, 80000], "p1_target_pct": 0.0, "p2_target_pct": 0.0, "daily_dd_pct": 3.0, "daily_dd_type": "Equity", "max_dd_pct": 10.0, "max_dd_type": "Smart Trailing", "min_days": 0, "time_limit": "Unlimited", "split": "80%–90%", "leverage": "1:100", "stop_required": False, "news_rule": "Restricted ±4 min", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
            {"type": "2-Step", "name": "2-Phase Challenge", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 8.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Equity", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 0, "time_limit": "Unlimited", "split": "80%–90%", "leverage": "1:100", "stop_required": False, "news_rule": "Restricted ±4 min", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
        ],
    },
    {
        "id": "aquafunded", "name": "AquaFunded", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "2-Step", "name": "Aqua 2-Step", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 8.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance/Equity", "max_dd_pct": 8.0, "max_dd_type": "Static", "min_days": 0, "time_limit": "Unlimited", "split": "90% (100% Add-on)", "leverage": "1:100", "stop_required": False, "news_rule": "Restricted ±2 min", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days (48h Express)"},
            {"type": "1-Step", "name": "Aqua 1-Step", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 9.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Equity", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 0, "time_limit": "Unlimited", "split": "90%", "leverage": "1:50", "stop_required": False, "news_rule": "Restricted ±2 min", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
            {"type": "Instant", "name": "Aqua Instant", "sizes": [5000, 10000, 25000, 50000, 100000], "p1_target_pct": 0.0, "p2_target_pct": 0.0, "daily_dd_pct": 3.0, "daily_dd_type": "Equity", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 0, "time_limit": "Unlimited", "split": "65%–95%", "leverage": "1:50", "stop_required": False, "news_rule": "Restricted", "weekend_rule": "Allowed", "ea_bots": "No", "consistency": "20% rule", "payout": "14 days"},
        ],
    },
    {
        "id": "larkfunding", "name": "Lark Funding", "category": "CFD / FX / Metals / Crypto / Indices",
        "programs": [
            {"type": "1-Step", "name": "1-Stage Evaluation", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Balance-based", "max_dd_pct": 6.0, "max_dd_type": "Static / Trailing option", "min_days": 0, "time_limit": "Unlimited", "split": "80%–90%", "leverage": "1:50", "stop_required": False, "news_rule": "Allowed (No high-impact open)", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
            {"type": "2-Step", "name": "2-Stage Evaluation", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 8.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance-based", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 0, "time_limit": "Unlimited", "split": "80%–90%", "leverage": "1:50", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "14 days"},
        ],
    },
    {
        "id": "breakout", "name": "Breakout (Kraken)", "category": "Crypto-Native",
        "programs": [
            {"type": "1-Step", "name": "1-Step Classic", "sizes": [5000, 10000, 25000, 50000, 100000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Dynamic EOD", "max_dd_pct": 6.0, "max_dd_type": "Static", "min_days": 0, "time_limit": "Unlimited", "split": "80%–90%", "leverage": "5x BTC/ETH · 2x Alts", "stop_required": False, "news_rule": "Allowed (24/7 Crypto)", "weekend_rule": "Allowed (24/7)", "ea_bots": "API / Bots Allowed", "consistency": "None", "payout": "On-demand (USDC)"},
            {"type": "2-Step", "name": "2-Step Classic", "sizes": [5000, 10000, 25000, 50000, 100000], "p1_target_pct": 5.0, "p2_target_pct": 10.0, "daily_dd_pct": 4.0, "daily_dd_type": "Dynamic EOD", "max_dd_pct": 8.0, "max_dd_type": "Static", "min_days": 0, "time_limit": "Unlimited", "split": "80%–90%", "leverage": "5x BTC/ETH", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "On-demand"},
        ],
    },
    {
        "id": "cryptofundtrader", "name": "Crypto Fund Trader", "category": "Crypto-Native + FX/Indices",
        "programs": [
            {"type": "2-Step", "name": "2-Phase Evaluation", "sizes": [5000, 10000, 25000, 50000, 100000, 200000], "p1_target_pct": 8.0, "p2_target_pct": 5.0, "daily_dd_pct": 5.0, "daily_dd_type": "Balance/Equity", "max_dd_pct": 10.0, "max_dd_type": "Static", "min_days": 5, "time_limit": "Unlimited", "split": "80%–90%", "leverage": "1:100 (1:100 Crypto)", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "15 days"},
            {"type": "1-Step", "name": "1-Phase Evaluation", "sizes": [5000, 10000, 25000, 50000, 100000], "p1_target_pct": 10.0, "p2_target_pct": 0.0, "daily_dd_pct": 4.0, "daily_dd_type": "Equity", "max_dd_pct": 6.0, "max_dd_type": "Trailing", "min_days": 5, "time_limit": "Unlimited", "split": "80%–90%", "leverage": "1:100", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Allowed", "ea_bots": "Allowed", "consistency": "None", "payout": "15 days"},
        ],
    },
    {
        "id": "topstep", "name": "Topstep", "category": "CME Futures (NQ / GC / 6E)",
        "programs": [
            {"type": "1-Step", "name": "Trading Combine", "sizes": [50000, 100000, 150000], "p1_target_pct": 6.0, "p2_target_pct": 0.0, "daily_dd_pct": 2.0, "daily_dd_type": "Daily Loss Limit ($1K/$2K/$3K)", "max_dd_pct": 4.0, "max_dd_type": "EOD Trailing ($2K/$3K/$4.5K)", "min_days": 2, "time_limit": "Unlimited (Monthly sub)", "split": "90% (First $10K 100%)", "leverage": "5–15 CME Contracts", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Closed by 15:10 CT daily", "ea_bots": "Manual only", "consistency": "50% Best Day (Combine)", "payout": "5 winning days ($200+)"},
        ],
    },
    {
        "id": "apex", "name": "Apex Trader Funding", "category": "CME Futures (NQ / GC / 6E)",
        "programs": [
            {"type": "1-Step", "name": "Rithmic / Tradovate Eval", "sizes": [25000, 50000, 100000, 150000, 250000, 300000], "p1_target_pct": 6.0, "p2_target_pct": 0.0, "daily_dd_pct": 0.0, "daily_dd_type": "No Hard Daily Limit", "max_dd_pct": 5.0, "max_dd_type": "Intraday Trailing (stops at start+$100)", "min_days": 7, "time_limit": "Unlimited (Monthly sub)", "split": "90% (First $25K 100%)", "leverage": "4–35 CME Contracts", "stop_required": False, "news_rule": "Allowed (No windfall)", "weekend_rule": "Closed 16:59 ET", "ea_bots": "Semi-auto allowed", "consistency": "30% Rule on Payouts", "payout": "Every 8 trading days"},
        ],
    },
    {
        "id": "takeprofittrader", "name": "Take Profit Trader", "category": "CME Futures (NQ / GC / 6E)",
        "programs": [
            {"type": "1-Step", "name": "PRO Evaluation", "sizes": [25000, 50000, 75000, 100000, 150000], "p1_target_pct": 6.0, "p2_target_pct": 0.0, "daily_dd_pct": 2.0, "daily_dd_type": "Daily Limit ($500–$3K)", "max_dd_pct": 4.0, "max_dd_type": "EOD Trailing (Eval) -> Intraday (PRO)", "min_days": 5, "time_limit": "Unlimited (Monthly sub)", "split": "80% (90% PRO+)", "leverage": "3–15 Contracts", "stop_required": False, "news_rule": "Restricted on PRO", "weekend_rule": "Closed daily", "ea_bots": "No", "consistency": "50% Best Day (Eval)", "payout": "Day 1 above buffer"},
        ],
    },
    {
        "id": "tradeify", "name": "Tradeify", "category": "CME Futures (NQ / GC / 6E)",
        "programs": [
            {"type": "1-Step", "name": "Growth / Advanced Eval", "sizes": [25000, 50000, 100000, 150000], "p1_target_pct": 6.0, "p2_target_pct": 0.0, "daily_dd_pct": 2.5, "daily_dd_type": "EOD / Daily Soft", "max_dd_pct": 4.0, "max_dd_type": "EOD Trailing", "min_days": 1, "time_limit": "Unlimited", "split": "90%", "leverage": "2–14 Contracts", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Closed daily", "ea_bots": "Manual", "consistency": "35% (Growth) / 20% (Straight)", "payout": "Every 5–10 days"},
            {"type": "Instant", "name": "Straight to Funded", "sizes": [25000, 50000, 100000, 150000], "p1_target_pct": 0.0, "p2_target_pct": 0.0, "daily_dd_pct": 2.5, "daily_dd_type": "Daily Limit", "max_dd_pct": 4.0, "max_dd_type": "EOD Trailing", "min_days": 10, "time_limit": "Unlimited", "split": "90%", "leverage": "2–12 Contracts", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Closed daily", "ea_bots": "Manual", "consistency": "20% Best Day", "payout": "Every 10 days"},
        ],
    },
    {
        "id": "myfundedfutures", "name": "My Funded Futures", "category": "CME Futures (NQ / GC / 6E)",
        "programs": [
            {"type": "1-Step", "name": "Starter / Expert Plan", "sizes": [50000, 100000, 150000], "p1_target_pct": 6.0, "p2_target_pct": 0.0, "daily_dd_pct": 2.4, "daily_dd_type": "Daily Loss (Expert none)", "max_dd_pct": 4.0, "max_dd_type": "EOD Trailing", "min_days": 1, "time_limit": "Unlimited", "split": "90% (First $10K 100%)", "leverage": "3–15 Contracts", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Closed daily", "ea_bots": "No", "consistency": "40% (Starter) / None (Expert)", "payout": "Every 5 winning days"},
        ],
    },
    {
        "id": "bulenox", "name": "Bulenox", "category": "CME Futures (NQ / GC / 6E)",
        "programs": [
            {"type": "1-Step", "name": "Master Account Eval", "sizes": [10000, 25000, 50000, 100000, 150000, 250000], "p1_target_pct": 6.0, "p2_target_pct": 0.0, "daily_dd_pct": 2.2, "daily_dd_type": "Daily Limit (Option 2)", "max_dd_pct": 5.0, "max_dd_type": "Trailing (Opt 1) / EOD (Opt 2)", "min_days": 5, "time_limit": "Unlimited", "split": "90% (First $10K 100%)", "leverage": "1–25 Contracts", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Closed daily", "ea_bots": "Manual", "consistency": "40% Rule", "payout": "10 trading days"},
        ],
    },
    {
        "id": "elitetraderfunding", "name": "Elite Trader Funding", "category": "CME Futures (NQ / GC / 6E)",
        "programs": [
            {"type": "1-Step", "name": "1-Step / Static / EOD", "sizes": [10000, 25000, 50000, 100000, 150000, 250000, 300000], "p1_target_pct": 6.0, "p2_target_pct": 0.0, "daily_dd_pct": 2.2, "daily_dd_type": "Daily Pause (EOD)", "max_dd_pct": 4.0, "max_dd_type": "Static / EOD / Trailing", "min_days": 5, "time_limit": "Unlimited", "split": "90% (First $12.5K 100%)", "leverage": "2–25 Contracts", "stop_required": False, "news_rule": "Allowed", "weekend_rule": "Closed daily", "ea_bots": "No", "consistency": "40% Best Day", "payout": "8–15 days"},
        ],
    },
]

# Remove extra entries if > 30; keep exact Top 30
TOP_30_PROP_FIRMS = [f for f in TOP_30_PROP_FIRMS if f["id"] != "dnafunded"][:30]


def list_prop_firms():
    return TOP_30_PROP_FIRMS


def fetch_live_prop_deals():
    """Fetch live prop firm deals, discounts, and promotions in real time from public RSS feeds."""
    now_utc = dt.datetime.now(dt.timezone.utc)
    seen_doc = fx.read_json("state/prop_deals.json") or {"seen_ids": []}
    seen_set = set(seen_doc.get("seen_ids") or [])
    firm_names = [f["name"].split("(")[0].strip() for f in TOP_30_PROP_FIRMS] + ["Funding Pips", "Take Profit", "Alpha Capital", "Blue Guardian", "Goat Funded", "Instant Funding", "Apex Trader"]

    urls = [
        "https://news.google.com/rss/search?q=%22prop+firm%22+(discount+OR+promo+OR+promotion+OR+coupon+OR+sale+OR+deal+OR+BOGO)&hl=en-US&gl=US&ceid=US:en",
        "https://news.google.com/rss/search?q=(FTMO+OR+FundedNext+OR+FundingPips+OR+The5ers+OR+Topstep+OR+Apex+OR+E8+OR+FXIFY+OR+Tradeify)+AND+(discount+OR+promo+OR+coupon+OR+sale+OR+offer)&hl=en-US&gl=US&ceid=US:en",
        "https://ftmo.com/en/feed/",
    ]

    deals = []
    seen_links = set()
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/xml, text/xml"})
            xml_txt = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", "replace")
            root = ET.fromstring(xml_txt)
            for it in root.findall(".//item"):
                title = (it.findtext("title") or "").strip()
                link = (it.findtext("link") or "").strip()
                pub = (it.findtext("pubDate") or "").strip()
                if not title or link in seen_links:
                    continue
                low = title.lower()
                # Filter out unrelated stock/seeking-alpha noise and non-promo reviews
                if any(bad in low for bad in ("seeking alpha", "nasdaq:", "nyse:", "dividend", "yield trading at")):
                    continue
                has_promo = any(kw in low for kw in ("discount", "promo", "coupon", "sale", "offer", "bogo", "free reset", "% off", "deal", "friendsgiving", "code"))
                if not has_promo:
                    continue
                seen_links.add(link)

                matched_firm = "Industry Promo"
                for fn in firm_names:
                    if fn.lower() in low:
                        matched_firm = fn
                        break

                badge = "PROMO"
                pct_m = re.search(r"(\d{1,2})\s*%\s*(?:off|discount)?", title, re.I)
                if pct_m:
                    badge = f"{pct_m.group(1)}% OFF"
                elif "bogo" in low or "buy one" in low:
                    badge = "BOGO"
                elif "free" in low:
                    badge = "FREE DEAL"

                pub_iso = pub
                try:
                    import email.utils
                    pdt = email.utils.parsedate_to_datetime(pub)
                    if pdt.tzinfo is None:
                        pdt = pdt.replace(tzinfo=dt.timezone.utc)
                    pub_iso = fx.fmt_ist(pdt)
                except Exception:
                    pass

                deal_id = link[:120]
                is_new = deal_id not in seen_set
                deals.append({
                    "id": deal_id,
                    "firm": matched_firm,
                    "badge": badge,
                    "title": title,
                    "link": link,
                    "time": pub_iso,
                    "is_new": is_new,
                })
        except Exception:
            pass

    deals.sort(key=lambda x: x["time"], reverse=True)
    deals = deals[:30]
    new_count = sum(1 for d in deals if d["is_new"])
    seen_doc["seen_ids"] = list(seen_set | {d["id"] for d in deals})[-250:]
    seen_doc["checked_at"] = fx.fmt_ist(now_utc)
    fx.write_json("state/prop_deals.json", seen_doc)

    return {
        "checked_at": seen_doc["checked_at"],
        "count": len(deals),
        "new_count": new_count,
        "deals": deals,
    }
