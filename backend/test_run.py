from parser import parse_all
from translator import translate
from engine import compute_indicators, run_backtest
from data_provider import get_bars, get_contract_spec

CODE = r"""
private SMA smaShort;
private SMA smaLong;
private ATR atr;
private double orHigh = 0;
private double orLow = double.MaxValue;
private bool orComplete = false;
private int tradesToday = 0;
private int lossesToday = 0;
private int consecutiveLosses = 0;
private bool blockNewTrades = false;
private bool longTriggered = false;
private bool shortTriggered = false;
private double entryPrice = 0;
private double initialStop = 0;
private double oneRTarget = 0;
private double twoRTarget = 0;
private bool firstTargetHit = false;
private bool trailingStopActive = false;
private double trailingStopPrice = 0;
private int weekOfYear = 0;
private int tradesThisWeek = 0;
private int lossesThisWeek = 0;

[NinjaScriptProperty]
public int SMA_Short { get; set; } = 10;
[NinjaScriptProperty]
public int SMA_Long { get; set; } = 50;
[NinjaScriptProperty]
public int ATR_Period { get; set; } = 14;
[NinjaScriptProperty]
public double MinORATR { get; set; } = 0.5;
[NinjaScriptProperty]
public double MaxORATR { get; set; } = 3.0;
[NinjaScriptProperty]
public double BodyPercentage { get; set; } = 0.5;
[NinjaScriptProperty]
public double RRRatio { get; set; } = 2.0;
[NinjaScriptProperty]
public int MaxTradesPerDay { get; set; } = 2;
[NinjaScriptProperty]
public int MaxLossesPerDay { get; set; } = 2;
[NinjaScriptProperty]
public int MaxLossesPerWeek { get; set; } = 4;
[NinjaScriptProperty]
public bool UseMomentumFilter { get; set; } = true;

protected override void OnStateChange()
{
    if (State == State.DataLoaded)
    {
        smaShort = SMA(SMA_Short);
        smaLong  = SMA(SMA_Long);
        atr      = ATR(ATR_Period);
    }
}

protected override void OnBarUpdate()
{
    if (BarsInProgress != 0) return;
    if (CurrentBar < Math.Max(SMA_Long, ATR_Period) + 20) return;

    int currentWeek = Time[0].Date.AddDays(-(int)Time[0].DayOfWeek).GetHashCode();
    if (weekOfYear != currentWeek)
    {
        weekOfYear = currentWeek;
        tradesThisWeek = 0;
        lossesThisWeek = 0;
        blockNewTrades = false;
    }

    if (Bars.IsFirstBarOfSession)
    {
        orHigh = 0;
        orLow = double.MaxValue;
        orComplete = false;
        tradesToday = 0;
        lossesToday = 0;
        consecutiveLosses = 0;
        blockNewTrades = false;
        longTriggered = false;
        shortTriggered = false;
        entryPrice = 0;
        initialStop = 0;
        oneRTarget = 0;
        twoRTarget = 0;
        firstTargetHit = false;
        trailingStopActive = false;
        trailingStopPrice = 0;
    }

    if (ToTime(Time[0]) >= 93000 && ToTime(Time[0]) <= 94500)
    {
        orHigh = Math.Max(orHigh, High[0]);
        orLow  = Math.Min(orLow,  Low[0]);
        return;
    }

    if (!orComplete && ToTime(Time[0]) > 94500)
        orComplete = true;

    if (!orComplete || ToTime(Time[0]) >= 160000) return;

    if (blockNewTrades || lossesToday >= MaxLossesPerDay || lossesThisWeek >= MaxLossesPerWeek) return;

    double hr  = ToTime(Time[0]) / 10000;
    double min = (ToTime(Time[0]) % 10000) / 100;
    if (hr < 10 || (hr == 12 && min > 59) || hr > 12) return;

    double orRange = orHigh - orLow;
    double atrVal  = atr[0];
    double body    = Math.Abs(Close[0] - Open[0]);
    double totalRange = High[0] - Low[0];
    if (totalRange == 0 || body / totalRange < BodyPercentage) return;

    if (ToTime(Time[0]) > 94500 && ToTime(Time[0]) <= 125900 && tradesToday < MaxTradesPerDay)
    {
        if (!longTriggered && Close[0] > orHigh && smaShort[0] >= smaLong[0]
            && orRange >= MinORATR * atrVal && orRange <= MaxORATR * atrVal && Close[0] > Open[0])
        {
            if (UseMomentumFilter && Close[0] <= High[1]) return;
            entryPrice  = Close[0];
            initialStop = entryPrice - Math.Min(orRange * 0.8, atrVal * 1.2);
            oneRTarget  = entryPrice + (entryPrice - initialStop);
            twoRTarget  = entryPrice + (entryPrice - initialStop) * RRRatio;
            firstTargetHit     = false;
            trailingStopActive = false;
            SetStopLoss("LongPartial", CalculationMode.Price, initialStop, false);
            SetStopLoss("LongTarget",  CalculationMode.Price, initialStop, false);
            EnterLong(1, "LongPartial");
            EnterLong(1, "LongTarget");
            tradesToday    += 1;
            tradesThisWeek += 1;
            longTriggered   = true;
        }
        if (!shortTriggered && Close[0] < orLow && smaShort[0] <= smaLong[0]
            && orRange >= MinORATR * atrVal && orRange <= MaxORATR * atrVal && Close[0] < Open[0])
        {
            if (UseMomentumFilter && Close[0] >= Low[1]) return;
            entryPrice  = Close[0];
            initialStop = entryPrice + Math.Min(orRange * 0.8, atrVal * 1.2);
            oneRTarget  = entryPrice - (initialStop - entryPrice);
            twoRTarget  = entryPrice - (initialStop - entryPrice) * RRRatio;
            firstTargetHit     = false;
            trailingStopActive = false;
            SetStopLoss("ShortPartial", CalculationMode.Price, initialStop, false);
            SetStopLoss("ShortTarget",  CalculationMode.Price, initialStop, false);
            EnterShort(1, "ShortPartial");
            EnterShort(1, "ShortTarget");
            tradesToday    += 1;
            tradesThisWeek += 1;
            shortTriggered  = true;
        }
    }

    if (Position.MarketPosition == MarketPosition.Long)
    {
        if (!firstTargetHit && Position.Quantity >= 2 && Close[0] >= oneRTarget)
        {
            ExitLong("LongPartial");
            firstTargetHit     = true;
            trailingStopActive = true;
            trailingStopPrice  = entryPrice + (oneRTarget - entryPrice) * 0.7;
        }
        if (trailingStopActive && Position.Quantity == 1)
        {
            double newTrail = Close[0] - (twoRTarget - oneRTarget) * 0.5;
            if (newTrail > trailingStopPrice)
            {
                trailingStopPrice = newTrail;
                SetStopLoss("LongTarget", CalculationMode.Price, trailingStopPrice, false);
            }
        }
        if (Position.Quantity == 1 && Close[0] >= twoRTarget)
            ExitLong("LongTarget");
        if (ToTime(Time[0]) == 154500)
        {
            ExitLong("LongPartial");
            ExitLong("LongTarget");
        }
    }

    if (Position.MarketPosition == MarketPosition.Short)
    {
        if (!firstTargetHit && Position.Quantity >= 2 && Close[0] <= oneRTarget)
        {
            ExitShort("ShortPartial");
            firstTargetHit     = true;
            trailingStopActive = true;
            trailingStopPrice  = entryPrice - (entryPrice - oneRTarget) * 0.7;
        }
        if (trailingStopActive && Position.Quantity == 1)
        {
            double newTrail = Close[0] + (oneRTarget - twoRTarget) * 0.5;
            if (newTrail < trailingStopPrice)
            {
                trailingStopPrice = newTrail;
                SetStopLoss("ShortTarget", CalculationMode.Price, trailingStopPrice, false);
            }
        }
        if (Position.Quantity == 1 && Close[0] <= twoRTarget)
            ExitShort("ShortTarget");
        if (ToTime(Time[0]) == 154500)
        {
            ExitShort("ShortPartial");
            ExitShort("ShortTarget");
        }
    }
}
"""

df, ticker = get_bars('YM', '5m', '2025-12-01', '2026-02-25')
spec = get_contract_spec(ticker)
print(f'Bars: {len(df)}  Ticker: {ticker}')

parsed = parse_all(CODE)
indicator_names  = list(parsed['indicators'].keys())
prop_names       = list(parsed['properties'].keys())
member_var_names = [k for k, v in parsed['member_vars'].items() if not v.get('is_indicator')]

translated = translate(parsed['on_bar_raw'], member_var_names, indicator_names, prop_names)
print('--- First 15 lines of translated code ---')
for i, l in enumerate(translated.split('\n')[:15], 1):
    print(f'{i:3}: {l}')

inds   = compute_indicators(df, parsed['indicators'], parsed['properties'])
result = run_backtest(df, inds, parsed['member_vars'], parsed['properties'], spec, translated)

print(f'\nTrades : {len(result["trades"])}')
print(f'Errors : {result["errors"]}')
for t in result['trades'][:10]:
    print(f'  {t["direction"]:5}  {str(t["entry_time"])[:16]} -> {str(t["exit_time"])[:16]}  pnl={t["pnl"]:8.2f}  {t["note"]}')
