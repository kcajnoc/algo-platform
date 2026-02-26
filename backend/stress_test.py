#!/usr/bin/env python
"""
Backtester stress test — 8 strategies of increasing complexity.
Run from backend/ directory:  python stress_test.py
"""
import sys, os
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

from parser import parse_all
from translator import translate
from engine import compute_indicators, run_backtest

SPEC = {'point_value': 5.0, 'tick_size': 0.25, 'tick_value': 1.25}

# ── Synthetic 5-min bars (60 trading days, ~4 680 bars) ────────────────────────

def make_bars(n_days=60, seed=42):
    rng = np.random.default_rng(seed)
    rows, idx = [], []
    price = 20_000.0
    day = datetime(2025, 1, 2)
    days_done = 0
    while days_done < n_days:
        if day.weekday() < 5:
            for m in range(78):   # 9:30 – 16:00
                dt = day + timedelta(hours=9, minutes=30 + m * 5)
                ret  = rng.normal(0, 0.0012)
                op   = price
                cl   = round(op * (1 + ret), 2)
                hi   = round(max(op, cl) + abs(rng.normal(0, 4)), 2)
                lo   = round(min(op, cl) - abs(rng.normal(0, 4)), 2)
                vol  = int(rng.uniform(300, 2000))
                rows.append({'open': op, 'high': hi, 'low': lo, 'close': cl, 'volume': vol})
                idx.append(dt)
                price = cl
            days_done += 1
        day += timedelta(days=1)
    return pd.DataFrame(rows, index=pd.DatetimeIndex(idx))

BARS = make_bars()

# ── Runner ─────────────────────────────────────────────────────────────────────

def run_strategy(name, code):
    try:
        parsed   = parse_all(code)
        mv_names = [k for k, v in parsed['member_vars'].items() if not v.get('is_indicator')]
        translated = translate(
            parsed['on_bar_raw'],
            mv_names,
            list(parsed['indicators'].keys()),
            list(parsed['properties'].keys()),
        )
        inds   = compute_indicators(BARS, parsed['indicators'], parsed['properties'])
        result = run_backtest(
            BARS, inds, parsed['member_vars'], parsed['properties'],
            SPEC, translated, commission=2.0, slippage=1,
        )
        errs   = result.get('errors', [])
        trades = result['trades']
        status = 'PASS' if not errs else 'WARN'
        return status, len(trades), errs[:2], translated
    except SyntaxError as e:
        return 'FAIL', 0, [f'SyntaxError line {e.lineno}: {e.msg}'], ''
    except Exception as e:
        return 'FAIL', 0, [str(e)], ''

# ── Strategies ─────────────────────────────────────────────────────────────────

STRATEGIES = {}

# ── 1. SMA crossover — baseline ────────────────────────────────────────────────
STRATEGIES['1_SMA_EMA_Crossover'] = """
private SMA smaFast;
private SMA smaSlow;
private EMA ema;
private ATR atr;

protected override void OnStateChange()
{
    if (State == State.DataLoaded)
    {
        smaFast = SMA(10);
        smaSlow = SMA(50);
        ema     = EMA(20);
        atr     = ATR(14);
    }
}

protected override void OnBarUpdate()
{
    if (BarsInProgress != 0 || CurrentBar < 60)
        return;

    double stopDist = atr[0] * 1.5;

    if (CrossAbove(smaFast, smaSlow, 1) && Close[0] > ema[0])
    {
        EnterLong(1, "Long");
        SetStopLoss("Long",  CalculationMode.Price, Close[0] - stopDist,       false);
        SetProfitTarget("Long",  CalculationMode.Price, Close[0] + stopDist * 2.0);
    }

    if (CrossBelow(smaFast, smaSlow, 1) && Close[0] < ema[0])
    {
        ExitLong("Long");
        EnterShort(1, "Short");
        SetStopLoss("Short", CalculationMode.Price, Close[0] + stopDist,       false);
        SetProfitTarget("Short", CalculationMode.Price, Close[0] - stopDist * 2.0);
    }
}
"""

# ── 2. RSI mean-reversion — bool tracking, type casts ─────────────────────────
STRATEGIES['2_RSI_Bool_TypeCasts'] = """
private RSI rsi;
private ATR atr;
private bool inLong  = false;
private bool inShort = false;

protected override void OnStateChange()
{
    if (State == State.DataLoaded)
    {
        rsi = RSI(14, 3);
        atr = ATR(14);
    }
}

protected override void OnBarUpdate()
{
    if (BarsInProgress != 0 || CurrentBar < 20)
        return;

    double atrVal  = atr[0];
    int    rsiInt  = (int)rsi[0];
    double bodyPct = (double)(Close[0] - Open[0]) / (High[0] - Low[0] + 0.0001);

    if (!inLong && !inShort && rsiInt < 30 && bodyPct > 0.4)
    {
        EnterLong(1, "RSI_Long");
        SetStopLoss("RSI_Long",   CalculationMode.Price, Low[0]  - atrVal,       false);
        SetProfitTarget("RSI_Long",   CalculationMode.Price, Close[0] + atrVal * 2.0);
        inLong = true;
    }

    if (!inLong && !inShort && rsiInt > 70 && bodyPct < -0.4)
    {
        EnterShort(1, "RSI_Short");
        SetStopLoss("RSI_Short",  CalculationMode.Price, High[0] + atrVal,       false);
        SetProfitTarget("RSI_Short",  CalculationMode.Price, Close[0] - atrVal * 2.0);
        inShort = true;
    }

    if (inLong  && Position.MarketPosition == MarketPosition.Flat) inLong  = false;
    if (inShort && Position.MarketPosition == MarketPosition.Flat) inShort = false;
}
"""

# ── 3. Bollinger bands — STDDEV, bool, compound conditions ────────────────────
STRATEGIES['3_BollingerBands_STDDEV'] = """
private SMA    sma;
private STDDEV stdDev;
private double upperBand;
private double lowerBand;
private int    Period     = 20;
private double Multiplier = 2.0;

protected override void OnStateChange()
{
    if (State == State.DataLoaded)
    {
        sma    = SMA(Period);
        stdDev = STDDEV(Period);
    }
}

protected override void OnBarUpdate()
{
    if (BarsInProgress != 0 || CurrentBar < Period + 5)
        return;

    upperBand = sma[0] + Multiplier * stdDev[0];
    lowerBand = sma[0] - Multiplier * stdDev[0];

    bool squeezed = (upperBand - lowerBand) / sma[0] < 0.005;

    if (!squeezed && Close[0] < lowerBand && Close[0] > Open[0] && Volume[0] > Volume[1])
    {
        EnterLong(1, "BB_Long");
        SetStopLoss("BB_Long",  CalculationMode.Price, lowerBand - stdDev[0] * 0.5, false);
        SetProfitTarget("BB_Long",  CalculationMode.Price, sma[0]);
    }

    if (!squeezed && Close[0] > upperBand && Close[0] < Open[0] && Volume[0] > Volume[1])
    {
        EnterShort(1, "BB_Short");
        SetStopLoss("BB_Short", CalculationMode.Price, upperBand + stdDev[0] * 0.5, false);
        SetProfitTarget("BB_Short", CalculationMode.Price, sma[0]);
    }
}
"""

# ── 4. Interpolated strings + TickSize + trailing stop ────────────────────────
STRATEGIES['4_Interp_Strings_TickSize'] = """
private EMA ema;
private ATR atr;
private double trailStop  = 0;
private bool   longActive = false;
private int    EMA_Period = 21;

protected override void OnStateChange()
{
    if (State == State.DataLoaded)
    {
        ema = EMA(EMA_Period);
        atr = ATR(14);
    }
}

protected override void OnBarUpdate()
{
    if (BarsInProgress != 0 || CurrentBar < 30)
        return;

    double atrVal  = atr[0];
    double tickAdj = TickSize * 2;

    if (!longActive && Close[0] > ema[0] && Close[1] <= ema[1])
    {
        trailStop = Low[0] - atrVal * 2.0 - tickAdj;
        EnterLong(1, "EMA_Trail");
        SetStopLoss("EMA_Trail", CalculationMode.Price, trailStop, false);
        longActive = true;
        Print($"Long entry at {Close[0]}, trail stop at {trailStop}");
    }

    if (longActive && Position.MarketPosition == MarketPosition.Long)
    {
        double newStop = High[0] - atrVal * 2.0;
        if (newStop > trailStop)
        {
            trailStop = newStop;
            SetStopLoss("EMA_Trail", CalculationMode.Price, trailStop, false);
        }
    }

    if (longActive && Position.MarketPosition == MarketPosition.Flat)
    {
        longActive = false;
        Print($"Closed at bar {CurrentBar}");
    }
}
"""

# ── 5. Session filter, ToTime, IsFirstBarOfSession, Math.* ───────────────────
STRATEGIES['5_Session_Time_Math'] = """
private SMA smaShort;
private SMA smaLong;
private ATR atr;
private bool   sessionActive = false;
private double sessionHigh   = 0;
private double sessionLow    = double.MaxValue;

protected override void OnStateChange()
{
    if (State == State.DataLoaded)
    {
        smaShort = SMA(5);
        smaLong  = SMA(20);
        atr      = ATR(14);
    }
}

protected override void OnBarUpdate()
{
    if (BarsInProgress != 0 || CurrentBar < 25)
        return;

    if (Bars.IsFirstBarOfSession)
    {
        sessionActive = true;
        sessionHigh   = 0;
        sessionLow    = double.MaxValue;
    }

    if (!sessionActive)
        return;

    sessionHigh = Math.Max(sessionHigh, High[0]);
    sessionLow  = Math.Min(sessionLow,  Low[0]);

    double range   = sessionHigh - sessionLow;
    double midLine = (sessionHigh + sessionLow) / 2.0;
    double atrVal  = atr[0];

    if (ToTime(Time[0]) >= 93000 && ToTime(Time[0]) < 154500)
    {
        if (CrossAbove(smaShort, smaLong, 1) && Close[0] > midLine && range > atrVal * 0.3)
        {
            EnterLong(1, "Sess_Long");
            SetStopLoss("Sess_Long",  CalculationMode.Price, Math.Max(sessionLow, Close[0] - atrVal * 1.5), false);
            SetProfitTarget("Sess_Long",  CalculationMode.Price, Close[0] + atrVal * 2.0);
        }

        if (CrossBelow(smaShort, smaLong, 1) && Close[0] < midLine && range > atrVal * 0.3)
        {
            EnterShort(1, "Sess_Short");
            SetStopLoss("Sess_Short", CalculationMode.Price, Math.Min(sessionHigh, Close[0] + atrVal * 1.5), false);
            SetProfitTarget("Sess_Short", CalculationMode.Price, Close[0] - atrVal * 2.0);
        }
    }

    if (ToTime(Time[0]) >= 154500)
    {
        ExitLong("Sess_Long");
        ExitShort("Sess_Short");
        sessionActive = false;
    }
}
"""

# ── 6. Ternary operators — known hard pattern ─────────────────────────────────
STRATEGIES['6_Ternary_Operators'] = """
private SMA sma;
private int consecutiveBullish = 0;
private int consecutiveBearish = 0;

protected override void OnStateChange()
{
    if (State == State.DataLoaded)
    {
        sma = SMA(20);
    }
}

protected override void OnBarUpdate()
{
    if (BarsInProgress != 0 || CurrentBar < 25)
        return;

    bool bullBar = Close[0] > Open[0];
    bool bearBar = Close[0] < Open[0];

    consecutiveBullish = bullBar ? consecutiveBullish + 1 : 0;
    consecutiveBearish = bearBar ? consecutiveBearish + 1 : 0;

    double stopSize = bullBar ? High[0] - Low[0] : Low[0] - High[0];

    if (consecutiveBullish >= 3 && Close[0] > sma[0])
    {
        EnterLong(1, "Consec_Long");
        SetStopLoss("Consec_Long",  CalculationMode.Price, Low[0]  - Math.Abs(stopSize), false);
    }

    if (consecutiveBearish >= 3 && Close[0] < sma[0])
    {
        EnterShort(1, "Consec_Short");
        SetStopLoss("Consec_Short", CalculationMode.Price, High[0] + Math.Abs(stopSize), false);
    }
}
"""

# ── 7. Multi-entry / partial exit / scaling ───────────────────────────────────
STRATEGIES['7_Partial_Exit_Scaling'] = """
private SMA sma;
private ATR atr;
private double entryPrice  = 0;
private double partialStop = 0;
private bool   partialDone = false;
private int    SMA_Period  = 50;

protected override void OnStateChange()
{
    if (State == State.DataLoaded)
    {
        sma = SMA(SMA_Period);
        atr = ATR(14);
    }
}

protected override void OnBarUpdate()
{
    if (BarsInProgress != 0 || CurrentBar < SMA_Period + 10)
        return;

    double atrVal = atr[0];

    if (Position.MarketPosition == MarketPosition.Flat)
    {
        partialDone = false;
        if (Close[0] > sma[0] && Close[1] <= sma[1])
        {
            entryPrice  = Close[0];
            partialStop = entryPrice - atrVal * 1.5;
            EnterLong(1, "Scale_Full");
            EnterLong(1, "Scale_Runner");
            SetStopLoss("Scale_Full",   CalculationMode.Price, partialStop, false);
            SetStopLoss("Scale_Runner", CalculationMode.Price, partialStop, false);
            SetProfitTarget("Scale_Full", CalculationMode.Price, entryPrice + atrVal * 1.5);
            SetProfitTarget("Scale_Runner", CalculationMode.Price, entryPrice + atrVal * 3.0);
        }
    }

    if (Position.MarketPosition == MarketPosition.Long && !partialDone)
    {
        if (Close[0] >= entryPrice + atrVal * 1.5)
        {
            partialDone = true;
            double newStop = entryPrice + TickSize;
            SetStopLoss("Scale_Runner", CalculationMode.Price, newStop, false);
            Print($"Half exit at {Close[0]}, runner stop → {newStop}");
        }
    }
}
"""

# ── 8. Kitchen sink — all features combined ───────────────────────────────────
STRATEGIES['8_Kitchen_Sink'] = """
private EMA    emaFast;
private EMA    emaSlow;
private RSI    rsi;
private ATR    atr;
private STDDEV stdDev;
private SMA    volSma;
private double highWater  = 0;
private int    tradeCount = 0;
private bool   inPosition = false;
private int    MaxTrades  = 5;
private int    RSI_Period = 14;
private int    ATR_Period = 14;

protected override void OnStateChange()
{
    if (State == State.DataLoaded)
    {
        emaFast = EMA(8);
        emaSlow = EMA(21);
        rsi     = RSI(RSI_Period, 3);
        atr     = ATR(ATR_Period);
        stdDev  = STDDEV(20);
        volSma  = SMA(20);
    }
}

protected override void OnBarUpdate()
{
    if (BarsInProgress != 0 || CurrentBar < 30)
        return;

    if (Bars.IsFirstBarOfSession)
    {
        tradeCount = 0;
        highWater  = Close[0];
    }

    highWater = Math.Max(highWater, Close[0]);

    double atrVal   = atr[0];
    double volRatio = Volume[0] / Math.Max(volSma[0], 1);
    double bodyPct  = Math.Abs(Close[0] - Open[0]) / Math.Max(High[0] - Low[0], 0.0001);

    if (tradeCount >= MaxTrades || inPosition)
        return;

    if (CrossAbove(emaFast, emaSlow, 1)
        && rsi[0] > 50 && rsi[0] < 70
        && volRatio > 1.2
        && bodyPct > 0.5
        && ToTime(Time[0]) < 153000)
    {
        double stop   = Low[0] - atrVal;
        double target = Close[0] + atrVal * 2.0;
        EnterLong(1, "Full_Long");
        SetStopLoss("Full_Long",    CalculationMode.Price, stop,   false);
        SetProfitTarget("Full_Long", CalculationMode.Price, target);
        inPosition = true;
        tradeCount++;
        Print($"Long #{tradeCount}: entry={Close[0]}, atr={atrVal}");
    }

    if (CrossBelow(emaFast, emaSlow, 1)
        && rsi[0] < 50 && rsi[0] > 30
        && volRatio > 1.2
        && bodyPct > 0.5
        && ToTime(Time[0]) < 153000)
    {
        double stop   = High[0] + atrVal;
        double target = Close[0] - atrVal * 2.0;
        EnterShort(1, "Full_Short");
        SetStopLoss("Full_Short",    CalculationMode.Price, stop,   false);
        SetProfitTarget("Full_Short", CalculationMode.Price, target);
        inPosition = true;
        tradeCount++;
        Print($"Short #{tradeCount}: entry={Close[0]}, atr={atrVal}");
    }

    if (inPosition && Position.MarketPosition == MarketPosition.Flat)
        inPosition = false;
}
"""

# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    bars = len(BARS)
    print(f"\n{'='*72}")
    print(f"  BACKTESTER STRESS TEST  |  {bars} bars  |  "
          f"{BARS.index[0].date()} to {BARS.index[-1].date()}")
    print(f"{'='*72}\n")

    results = []
    for name, code in STRATEGIES.items():
        status, n_trades, errs, translated = run_strategy(name, code)
        results.append((name, status, n_trades, errs, translated))

    GREEN  = '\033[92m'
    YELLOW = '\033[93m'
    RED    = '\033[91m'
    RESET  = '\033[0m'

    W = 36
    print(f"{'Strategy':<{W}} {'Status':<8} {'Trades':<8} Note")
    print('-' * 72)
    for name, status, n_trades, errs, _ in results:
        c = GREEN if status == 'PASS' else YELLOW if status == 'WARN' else RED
        note = (errs[0][:45] + '…') if errs else ''
        print(f"{name:<{W}} {c}{status:<8}{RESET} {n_trades:<8} {note}")

    passed = sum(1 for _, s, *_ in results if s == 'PASS')
    warned = sum(1 for _, s, *_ in results if s == 'WARN')
    failed = sum(1 for _, s, *_ in results if s == 'FAIL')

    print(f"\n{'='*72}")
    print(f"  {GREEN}{passed} PASS{RESET}  |  {YELLOW}{warned} WARN{RESET}  |  {RED}{failed} FAIL{RESET}")
    print(f"{'='*72}\n")

    # Detail for failures / warnings
    for name, status, n_trades, errs, translated in results:
        if errs:
            print(f"\n{'-'*72}")
            print(f"  {name}  [{status}]")
            print(f"{'-'*72}")
            for e in errs:
                print(f"  ERROR: {e[:300]}")
            if status == 'FAIL' and translated:
                lines = translated.split('\n')
                print(f"\n  Translated (first 30 lines):")
                for i, l in enumerate(lines[:30], 1):
                    print(f"  {i:3}: {l}")

if __name__ == '__main__':
    main()
