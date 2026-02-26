import requests
import json
import time
import traceback

BASE_URL = "http://localhost:8000"
BACKTEST_URL = f"{BASE_URL}/backtest"

COMMON = {
    "symbol": "YM",
    "interval": "5m",
    "start": "2026-01-15",
    "end": "2026-02-20",
    "capital": 100000,
}

TESTS = [
    {
        "id": 1,
        "name": "NinjaScript SMA Crossover (basic)",
        "mode": "code",
        "payload": {
            **COMMON,
            "mode": "code",
            "code": """
private SMA smaFast;
private SMA smaSlow;
protected override void OnStateChange() {
    if (State == State.DataLoaded) {
        smaFast = SMA(10);
        smaSlow = SMA(50);
    }
}
protected override void OnBarUpdate() {
    if (BarsInProgress != 0 || CurrentBar < 50) return;
    if (CrossAbove(smaFast, smaSlow, 1)) EnterLong(1, "Long");
    if (CrossBelow(smaFast, smaSlow, 1)) ExitLong("Long");
}
""",
        },
    },
    {
        "id": 2,
        "name": "NinjaScript EMA + RSI combo",
        "mode": "code",
        "payload": {
            **COMMON,
            "mode": "code",
            "code": """
private EMA ema;
private RSI rsi;
protected override void OnStateChange() {
    if (State == State.DataLoaded) {
        ema = EMA(20);
        rsi = RSI(14, 1);
    }
}
protected override void OnBarUpdate() {
    if (BarsInProgress != 0 || CurrentBar < 20) return;
    if (Close[0] > ema[0] && rsi[0] < 70) EnterLong(1, "Long");
    if (Close[0] < ema[0] || rsi[0] > 80) ExitLong("Long");
}
""",
        },
    },
    {
        "id": 3,
        "name": "NinjaScript ATR-based with stop loss",
        "mode": "code",
        "payload": {
            **COMMON,
            "mode": "code",
            "code": """
private ATR atr;
private SMA sma;
protected override void OnStateChange() {
    if (State == State.DataLoaded) {
        atr = ATR(14);
        sma = SMA(20);
    }
}
protected override void OnBarUpdate() {
    if (BarsInProgress != 0 || CurrentBar < 20) return;
    if (Close[0] > sma[0] && atr[0] > 10) EnterLong(1, "Long");
    if (Close[0] < sma[0]) ExitLong("Long");
    if (Close[0] < sma[0] && atr[0] > 10) EnterShort(1, "Short");
    if (Close[0] > sma[0]) ExitShort("Short");
}
""",
        },
    },
    {
        "id": 4,
        "name": "NinjaScript Bollinger Band strategy",
        "mode": "code",
        "payload": {
            **COMMON,
            "mode": "code",
            "code": """
private Bollinger bb;
protected override void OnStateChange() {
    if (State == State.DataLoaded) {
        bb = Bollinger(20, 2);
    }
}
protected override void OnBarUpdate() {
    if (BarsInProgress != 0 || CurrentBar < 20) return;
    if (CrossAbove(Close, bb.Lower, 1)) EnterLong(1, "Long");
    if (CrossAbove(Close, bb.Middle, 1)) ExitLong("Long");
    if (CrossBelow(Close, bb.Upper, 1)) EnterShort(1, "Short");
    if (CrossBelow(Close, bb.Middle, 1)) ExitShort("Short");
}
""",
        },
    },
    {
        "id": 5,
        "name": "NinjaScript with properties (FastPeriod/SlowPeriod)",
        "mode": "code",
        "payload": {
            **COMMON,
            "mode": "code",
            "code": """
[NinjaScriptProperty]
public int FastPeriod { get; set; } = 10;
[NinjaScriptProperty]
public int SlowPeriod { get; set; } = 30;
private SMA fast;
private SMA slow;
protected override void OnStateChange() {
    if (State == State.DataLoaded) {
        fast = SMA(FastPeriod);
        slow = SMA(SlowPeriod);
    }
}
protected override void OnBarUpdate() {
    if (BarsInProgress != 0 || CurrentBar < SlowPeriod) return;
    if (CrossAbove(fast, slow, 1)) EnterLong(1, "Long");
    if (CrossBelow(fast, slow, 1)) ExitLong("Long");
}
""",
        },
    },
    {
        "id": 6,
        "name": "NinjaScript Long/short with time filter",
        "mode": "code",
        "payload": {
            **COMMON,
            "mode": "code",
            "code": """
private SMA sma;
protected override void OnStateChange() {
    if (State == State.DataLoaded) { sma = SMA(20); }
}
protected override void OnBarUpdate() {
    if (BarsInProgress != 0 || CurrentBar < 20) return;
    if (ToTime(Time[0]) >= 90000 && ToTime(Time[0]) <= 160000) {
        if (CrossAbove(Close, sma, 1)) EnterLong(1, "Long");
        if (CrossBelow(Close, sma, 1)) ExitLong("Long");
    }
}
""",
        },
    },
    {
        "id": 7,
        "name": "MQL5 SMA crossover",
        "mode": "mql5",
        "payload": {
            **COMMON,
            "mode": "mql5",
            "code": """
#include <Trade\\Trade.mqh>
CTrade trade;
input int FastPeriod = 10;
input int SlowPeriod = 50;
input double LotSize = 1.0;
int fastHandle, slowHandle;
double fastBuffer[], slowBuffer[];
int OnInit() {
    fastHandle = iMA(_Symbol, _Period, FastPeriod, 0, MODE_SMA, PRICE_CLOSE);
    slowHandle = iMA(_Symbol, _Period, SlowPeriod, 0, MODE_SMA, PRICE_CLOSE);
    ArraySetAsSeries(fastBuffer, true);
    ArraySetAsSeries(slowBuffer, true);
    return INIT_SUCCEEDED;
}
void OnTick() {
    if (CopyBuffer(fastHandle, 0, 0, 3, fastBuffer) < 0) return;
    if (CopyBuffer(slowHandle, 0, 0, 3, slowBuffer) < 0) return;
    double fastMA = fastBuffer[0];
    double slowMA = slowBuffer[0];
    double fastMA_prev = fastBuffer[1];
    double slowMA_prev = slowBuffer[1];
    bool crossAbove = fastMA > slowMA && fastMA_prev <= slowMA_prev;
    bool crossBelow = fastMA < slowMA && fastMA_prev >= slowMA_prev;
    if (crossAbove && !PositionSelect(_Symbol))
        trade.Buy(LotSize, _Symbol);
    if (crossBelow && PositionSelect(_Symbol))
        trade.PositionClose(_Symbol);
}
""",
        },
    },
    {
        "id": 8,
        "name": "MQL5 RSI strategy",
        "mode": "mql5",
        "payload": {
            **COMMON,
            "mode": "mql5",
            "code": """
#include <Trade\\Trade.mqh>
CTrade trade;
input int RSIPeriod = 14;
input double LotSize = 1.0;
input double OverboughtLevel = 70.0;
input double OversoldLevel = 30.0;
int rsiHandle;
double rsiBuffer[];
int OnInit() {
    rsiHandle = iRSI(_Symbol, _Period, RSIPeriod, PRICE_CLOSE);
    ArraySetAsSeries(rsiBuffer, true);
    return INIT_SUCCEEDED;
}
void OnTick() {
    if (CopyBuffer(rsiHandle, 0, 0, 3, rsiBuffer) < 0) return;
    double rsi = rsiBuffer[0];
    double rsi_prev = rsiBuffer[1];
    bool crossAbove30 = rsi > OversoldLevel && rsi_prev <= OversoldLevel;
    bool crossBelow70 = rsi < OverboughtLevel && rsi_prev >= OverboughtLevel;
    if (crossAbove30 && !PositionSelect(_Symbol))
        trade.Buy(LotSize, _Symbol);
    if (crossBelow70 && PositionSelect(_Symbol))
        trade.PositionClose(_Symbol);
}
""",
        },
    },
    {
        "id": 9,
        "name": "MQL5 with SL/TP",
        "mode": "mql5",
        "payload": {
            **COMMON,
            "mode": "mql5",
            "code": """
#include <Trade\\Trade.mqh>
CTrade trade;
input int MAPeriod = 20;
input double LotSize = 1.0;
input int StopLossPips = 50;
input int TakeProfitPips = 100;
int maHandle;
double maBuffer[];
int OnInit() {
    maHandle = iMA(_Symbol, _Period, MAPeriod, 0, MODE_EMA, PRICE_CLOSE);
    ArraySetAsSeries(maBuffer, true);
    return INIT_SUCCEEDED;
}
void OnTick() {
    if (CopyBuffer(maHandle, 0, 0, 3, maBuffer) < 0) return;
    double ma = maBuffer[0];
    double ma_prev = maBuffer[1];
    double point = 0.25;
    double sl = 0.0;
    double tp = 0.0;
    bool crossAbove = Close[0] > ma && Close[1] <= ma_prev;
    bool crossBelow = Close[0] < ma && Close[1] >= ma_prev;
    if (crossAbove && !PositionSelect(_Symbol)) {
        sl = Close[0] - StopLossPips * point;
        tp = Close[0] + TakeProfitPips * point;
        trade.Buy(LotSize, _Symbol, 0, sl, tp);
    }
    if (crossBelow && PositionSelect(_Symbol))
        trade.PositionClose(_Symbol);
}
""",
        },
    },
    {
        "id": 10,
        "name": "MQL5 EMA + ATR",
        "mode": "mql5",
        "payload": {
            **COMMON,
            "mode": "mql5",
            "code": """
#include <Trade\\Trade.mqh>
CTrade trade;
input int EMAPeriod = 20;
input int ATRPeriod = 14;
input double LotSize = 1.0;
int emaHandle, atrHandle;
double emaBuffer[], atrBuffer[];
int OnInit() {
    emaHandle = iMA(_Symbol, _Period, EMAPeriod, 0, MODE_EMA, PRICE_CLOSE);
    atrHandle = iATR(_Symbol, _Period, ATRPeriod);
    ArraySetAsSeries(emaBuffer, true);
    ArraySetAsSeries(atrBuffer, true);
    return INIT_SUCCEEDED;
}
void OnTick() {
    if (CopyBuffer(emaHandle, 0, 0, 3, emaBuffer) < 0) return;
    if (CopyBuffer(atrHandle, 0, 0, 3, atrBuffer) < 0) return;
    double ema = emaBuffer[0];
    double atr = atrBuffer[0];
    bool longSignal = Close[0] > ema && atr > 5.0;
    bool exitSignal = Close[0] < ema;
    if (longSignal && !PositionSelect(_Symbol))
        trade.Buy(LotSize, _Symbol);
    if (exitSignal && PositionSelect(_Symbol))
        trade.PositionClose(_Symbol);
}
""",
        },
    },
    # Edge cases
    {
        "id": 11,
        "name": "Edge: Empty code",
        "mode": "code",
        "payload": {
            **COMMON,
            "mode": "code",
            "code": "",
        },
        "expect_error": True,
    },
    {
        "id": 12,
        "name": "Edge: Invalid symbol",
        "mode": "code",
        "payload": {
            "symbol": "FAKESYM999",
            "interval": "5m",
            "start": "2026-01-15",
            "end": "2026-02-20",
            "capital": 100000,
            "mode": "code",
            "code": """
private SMA smaFast;
private SMA smaSlow;
protected override void OnStateChange() {
    if (State == State.DataLoaded) {
        smaFast = SMA(10);
        smaSlow = SMA(50);
    }
}
protected override void OnBarUpdate() {
    if (BarsInProgress != 0 || CurrentBar < 50) return;
    if (CrossAbove(smaFast, smaSlow, 1)) EnterLong(1, "Long");
    if (CrossBelow(smaFast, smaSlow, 1)) ExitLong("Long");
}
""",
        },
        "expect_error": True,
    },
    {
        "id": 13,
        "name": "Edge: Walk-forward enabled (wf_split=0.7)",
        "mode": "code",
        "payload": {
            **COMMON,
            "mode": "code",
            "walk_forward": True,
            "wf_split": 0.7,
            "code": """
private SMA smaFast;
private SMA smaSlow;
protected override void OnStateChange() {
    if (State == State.DataLoaded) {
        smaFast = SMA(10);
        smaSlow = SMA(50);
    }
}
protected override void OnBarUpdate() {
    if (BarsInProgress != 0 || CurrentBar < 50) return;
    if (CrossAbove(smaFast, smaSlow, 1)) EnterLong(1, "Long");
    if (CrossBelow(smaFast, smaSlow, 1)) ExitLong("Long");
}
""",
        },
    },
    {
        "id": 14,
        "name": "Edge: Fill on open + spread (fill_on_open=true, spread_ticks=2)",
        "mode": "code",
        "payload": {
            **COMMON,
            "mode": "code",
            "fill_on_open": True,
            "spread_ticks": 2,
            "code": """
private SMA smaFast;
private SMA smaSlow;
protected override void OnStateChange() {
    if (State == State.DataLoaded) {
        smaFast = SMA(10);
        smaSlow = SMA(50);
    }
}
protected override void OnBarUpdate() {
    if (BarsInProgress != 0 || CurrentBar < 50) return;
    if (CrossAbove(smaFast, smaSlow, 1)) EnterLong(1, "Long");
    if (CrossBelow(smaFast, smaSlow, 1)) ExitLong("Long");
}
""",
        },
    },
]


def run_tests():
    results = []
    total = len(TESTS)

    print(f"{'='*70}")
    print(f"AlphaTest Backtester API Stress Test — {total} tests")
    print(f"Endpoint: {BACKTEST_URL}")
    print(f"{'='*70}\n")

    for test in TESTS:
        test_id = test["id"]
        name = test["name"]
        payload = test["payload"]
        expect_error = test.get("expect_error", False)

        print(f"[{test_id:02d}/{total}] {name}")
        print(f"       Mode: {payload.get('mode','?')} | Symbol: {payload.get('symbol','?')} | Interval: {payload.get('interval','?')}")

        t0 = time.time()
        result = {
            "id": test_id,
            "name": name,
            "expect_error": expect_error,
            "http_status": None,
            "elapsed": None,
            "success": False,
            "trade_count": None,
            "metrics": {},
            "error": None,
            "traceback_in_response": False,
            "raw_error": None,
        }

        try:
            resp = requests.post(BACKTEST_URL, json=payload, timeout=60)
            elapsed = time.time() - t0
            result["elapsed"] = round(elapsed, 2)
            result["http_status"] = resp.status_code

            try:
                data = resp.json()
            except Exception:
                data = {"raw": resp.text[:500]}

            if resp.status_code == 200:
                # Check for error field in 200 response
                if "error" in data and data["error"]:
                    result["error"] = str(data["error"])
                    result["success"] = False
                    # Check for Python traceback
                    err_str = str(data.get("error", "")) + str(data.get("detail", ""))
                    if "Traceback" in err_str or "traceback" in err_str.lower():
                        result["traceback_in_response"] = True
                    status_str = "ERROR (in 200)"
                    if expect_error:
                        status_str = "EXPECTED ERROR (in 200)"
                else:
                    trades = data.get("trades", [])
                    result["trade_count"] = len(trades)
                    metrics = data.get("metrics", {})
                    result["metrics"] = {
                        k: metrics.get(k)
                        for k in [
                            "total_trades",
                            "net_profit",
                            "win_rate",
                            "profit_factor",
                            "max_drawdown",
                            "sharpe_ratio",
                        ]
                    }
                    result["success"] = True
                    status_str = "PASS"
                    if expect_error:
                        status_str = "UNEXPECTED PASS (expected error)"
            else:
                # Non-200 response
                err_text = ""
                if isinstance(data, dict):
                    err_text = str(data.get("detail", data.get("error", str(data))))
                else:
                    err_text = str(data)
                result["error"] = err_text[:300]
                result["raw_error"] = resp.text[:500]
                # Check for traceback
                if "Traceback" in resp.text or "traceback" in resp.text.lower():
                    result["traceback_in_response"] = True
                status_str = "FAIL" if not expect_error else "EXPECTED FAIL"
                result["success"] = expect_error  # expected errors are "ok"

        except requests.exceptions.Timeout:
            elapsed = time.time() - t0
            result["elapsed"] = round(elapsed, 2)
            result["error"] = "REQUEST TIMEOUT (>60s)"
            status_str = "TIMEOUT"
        except Exception as e:
            elapsed = time.time() - t0
            result["elapsed"] = round(elapsed, 2)
            result["error"] = str(e)
            status_str = "EXCEPTION"

        results.append(result)

        # Print per-test summary
        print(f"       Status: HTTP {result['http_status']} | {status_str} | {result['elapsed']}s")
        if result["trade_count"] is not None:
            m = result["metrics"]
            print(f"       Trades: {result['trade_count']} | Net P&L: {m.get('net_profit')} | Win%: {m.get('win_rate')} | PF: {m.get('profit_factor')}")
        if result["error"]:
            print(f"       Error: {result['error'][:200]}")
        if result["traceback_in_response"]:
            print(f"       *** PYTHON TRACEBACK FOUND IN RESPONSE ***")
        print()

    # ── Final summary ──────────────────────────────────────────────────────────
    print(f"\n{'='*70}")
    print("FINAL SUMMARY")
    print(f"{'='*70}")

    passed = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"] and not r["expect_error"]]
    expected_errors = [r for r in results if r["expect_error"]]
    tracebacks = [r for r in results if r["traceback_in_response"]]

    print(f"Total tests : {total}")
    print(f"Passed      : {len(passed)}")
    print(f"Failed      : {len(failed)}")
    print(f"Edge cases  : {len(expected_errors)}")
    print(f"Tracebacks  : {len(tracebacks)}")
    print()

    if failed:
        print("FAILURES:")
        for r in failed:
            print(f"  [{r['id']:02d}] {r['name']}")
            print(f"       HTTP {r['http_status']} | {r['error'][:150] if r['error'] else 'no error msg'}")
    else:
        print("No unexpected failures.")

    if tracebacks:
        print("\nTRACEBACKS IN RESPONSES:")
        for r in tracebacks:
            print(f"  [{r['id']:02d}] {r['name']}")
            print(f"       {r['error'][:200]}")

    print("\nDETAILED RESULTS TABLE:")
    print(f"{'ID':<4} {'Name':<45} {'HTTP':<6} {'Trades':<8} {'Net P&L':<12} {'Win%':<8} {'Status'}")
    print("-" * 100)
    for r in results:
        m = r["metrics"]
        trade_str = str(r["trade_count"]) if r["trade_count"] is not None else "N/A"
        pnl_str = str(round(m.get("net_profit") or 0, 2)) if m.get("net_profit") is not None else "N/A"
        win_str = str(round((m.get("win_rate") or 0) * 100, 1)) + "%" if m.get("win_rate") is not None else "N/A"
        status = "PASS" if r["success"] else ("EXP.ERR" if r["expect_error"] else "FAIL")
        name_short = r["name"][:44]
        print(f"{r['id']:<4} {name_short:<45} {str(r['http_status']):<6} {trade_str:<8} {pnl_str:<12} {win_str:<8} {status}")

    return results


if __name__ == "__main__":
    run_tests()
