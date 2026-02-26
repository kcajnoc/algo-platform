"""
Bar-by-bar NinjaTrader simulation engine.

Provides the `Simulator` class whose methods mirror the NinjaTrader Strategy API
and whose state tracks positions, trades, and equity across bars.
"""

import math
import numpy as np
import pandas as pd
from typing import Optional


# ── Position helper ────────────────────────────────────────────────────────────

class _Position:
    def __init__(self):
        self.market_position = "Flat"
        self.quantity        = 0
        self.average_price   = 0.0


# ── Simulator ─────────────────────────────────────────────────────────────────

class Simulator:
    def __init__(self, bars: pd.DataFrame, indicators: dict,
                 member_vars: dict, props: dict, contract_spec: dict,
                 commission: float = 0.0, slippage_ticks: int = 0,
                 fill_on_open: bool = False, spread_ticks: int = 0):
        self.bars            = bars
        self._inds           = indicators       # {name: ndarray aligned to bars}
        self.i               = 0
        self.position        = _Position()
        self.spec            = contract_spec    # point_value, tick_size, tick_value
        self._commission     = commission
        self._slippage_ticks = slippage_ticks
        self.fill_on_open    = fill_on_open
        self.spread_ticks    = spread_ticks

        # ── Strategy state (member vars + props) ──────────────────────────────
        for name, info in member_vars.items():
            if not info.get("is_indicator"):
                try:
                    val = eval(str(info["default"]))
                except Exception:
                    val = None
                setattr(self, name, val)

        for name, info in props.items():
            if not hasattr(self, name):
                try:
                    val = eval(str(info["default"]))
                except Exception:
                    val = 0
                setattr(self, name, val)

        # ── Order books ───────────────────────────────────────────────────────
        self._open_longs    = {}  # {signal: {qty, entry_price, entry_time}}
        self._open_shorts   = {}
        self._pending_longs  = {}  # {signal: {qty}} — awaiting next-bar fill
        self._pending_shorts = {}
        self._stops         = {}  # {signal: price}
        self._targets       = {}  # {signal: price}

        # ── Results ───────────────────────────────────────────────────────────
        self.trades  = []
        self.equity  = [0.0]   # one entry per bar
        self._cum_pnl = 0.0

        # ── Logging ───────────────────────────────────────────────────────────
        self._log = []

    # ── Price accessors ───────────────────────────────────────────────────────

    def _close(self, n=0):  return float(self.bars.iloc[self.i - n]["close"])
    def _open(self, n=0):   return float(self.bars.iloc[self.i - n]["open"])
    def _high(self, n=0):   return float(self.bars.iloc[self.i - n]["high"])
    def _low(self, n=0):    return float(self.bars.iloc[self.i - n]["low"])
    def _volume(self, n=0): return float(self.bars.iloc[self.i - n]["volume"])

    # ── Indicator accessor ────────────────────────────────────────────────────

    def _ind(self, name: str, offset: int = 0):
        arr = self._inds.get(name)
        if arr is None:
            return 0.0
        idx = self.i - offset
        if idx < 0 or idx >= len(arr):
            return 0.0
        v = arr[idx]
        return float(v) if not np.isnan(v) else 0.0

    # ── Time helpers ──────────────────────────────────────────────────────────

    def _to_time(self, offset: int = 0) -> int:
        """Returns HHMMSS integer (NinjaTrader ToTime style)."""
        dt = self.bars.index[self.i - offset]
        return dt.hour * 10000 + dt.minute * 100 + dt.second

    def _is_first_bar_of_session(self) -> bool:
        if self.i == 0:
            return True
        curr = self.bars.index[self.i].date()
        prev = self.bars.index[self.i - 1].date()
        return curr != prev

    # ── NT order methods ──────────────────────────────────────────────────────

    def enter_long(self, qty=1, signal="Long"):
        if signal in self._open_longs or signal in self._pending_longs:
            return
        if self._open_shorts or self._pending_shorts:
            return
        if self.fill_on_open:
            self._pending_longs[signal] = {"qty": qty}
        else:
            price = self._close()
            self._open_longs[signal] = {
                "qty": qty, "entry_price": price,
                "entry_time": self.bars.index[self.i]
            }
            self._update_position()

    def enter_short(self, qty=1, signal="Short"):
        if signal in self._open_shorts or signal in self._pending_shorts:
            return
        if self._open_longs or self._pending_longs:
            return
        if self.fill_on_open:
            self._pending_shorts[signal] = {"qty": qty}
        else:
            price = self._close()
            self._open_shorts[signal] = {
                "qty": qty, "entry_price": price,
                "entry_time": self.bars.index[self.i]
            }
            self._update_position()

    def exit_long(self, signal=""):
        if not self._open_longs:
            return
        to_close = list(self._open_longs.keys()) if not signal else \
                   ([signal] if signal in self._open_longs else [])
        high, low = self._high(), self._low()
        for s in to_close:
            target = self._targets.get(s)
            stop   = self._stops.get(s)
            if target is not None and high >= target:
                price = target
            elif stop is not None and low <= stop:
                price = stop
            else:
                price = self._close()
            lot = self._open_longs.pop(s)
            self._record_trade("Long", lot["entry_time"], lot["entry_price"],
                               self.bars.index[self.i], price, lot["qty"])
            self._stops.pop(s, None)
            self._targets.pop(s, None)
        self._update_position()

    def exit_short(self, signal=""):
        if not self._open_shorts:
            return
        to_close = list(self._open_shorts.keys()) if not signal else \
                   ([signal] if signal in self._open_shorts else [])
        high, low = self._high(), self._low()
        for s in to_close:
            target = self._targets.get(s)
            stop   = self._stops.get(s)
            if target is not None and low <= target:
                price = target
            elif stop is not None and high >= stop:
                price = stop
            else:
                price = self._close()
            lot = self._open_shorts.pop(s)
            self._record_trade("Short", lot["entry_time"], lot["entry_price"],
                               self.bars.index[self.i], price, lot["qty"])
            self._stops.pop(s, None)
            self._targets.pop(s, None)
        self._update_position()

    def set_stop_loss(self, signal="", mode="Price", price=0.0, is_trail=False):
        if float(price) != 0.0:
            self._stops[signal] = float(price)

    def set_profit_target(self, signal="", mode="Price", price=0.0):
        if float(price) != 0.0:
            self._targets[signal] = float(price)

    def _print(self, *args):
        self._log.append(" ".join(str(a) for a in args))

    # ── MQL5 position query helpers ───────────────────────────────────────────

    def has_position(self) -> bool:
        return bool(self._open_longs or self._open_shorts)

    def is_long(self) -> bool:
        return bool(self._open_longs)

    def is_short(self) -> bool:
        return bool(self._open_shorts)

    def position_profit(self) -> float:
        """Unrealized P&L of all open positions at current bar's close."""
        close = self._close()
        pv    = self.spec.get("point_value", 1.0)
        pnl   = sum((close - lot["entry_price"]) * lot["qty"] * pv
                    for lot in self._open_longs.values())
        pnl  += sum((lot["entry_price"] - close) * lot["qty"] * pv
                    for lot in self._open_shorts.values())
        return round(pnl, 2)

    def modify_position(self, sl: float = 0.0, tp: float = 0.0):
        """MQL5 trade.PositionModify — update SL/TP on all open positions."""
        for sig in list(self._open_longs):
            if sl != 0.0:
                self._stops[sig]   = float(sl)
            if tp != 0.0:
                self._targets[sig] = float(tp)
        for sig in list(self._open_shorts):
            if sl != 0.0:
                self._stops[sig]   = float(sl)
            if tp != 0.0:
                self._targets[sig] = float(tp)

    def _cross_above(self, a: str, b: str) -> bool:
        """True if series a crossed above series b on this bar."""
        a0 = self._ind(a, 0); a1 = self._ind(a, 1)
        b0 = self._ind(b, 0); b1 = self._ind(b, 1)
        return a0 > b0 and a1 <= b1

    def _cross_below(self, a: str, b: str) -> bool:
        """True if series a crossed below series b on this bar."""
        a0 = self._ind(a, 0); a1 = self._ind(a, 1)
        b0 = self._ind(b, 0); b1 = self._ind(b, 1)
        return a0 < b0 and a1 >= b1

    def _time(self, n: int = 0):
        """Return the bar's pandas Timestamp (supports .hour, .minute, .dayofweek, etc.)"""
        idx = max(0, self.i - n)
        return self.bars.index[idx]

    def _week_id(self) -> int:
        """Unique integer per calendar week: year*100 + ISO week number."""
        dt  = self.bars.index[self.i]
        iso = dt.isocalendar()
        return int(iso[0]) * 100 + int(iso[1])

    # ── Fill pending orders at next bar's open ────────────────────────────────

    def _fill_pending(self):
        """Fill any pending entries at the current bar's open (fill_on_open mode)."""
        if not (self._pending_longs or self._pending_shorts):
            return
        tick_size   = float(self.spec.get("tick_size", 0.01))
        spread_half = self.spread_ticks / 2.0
        open_price  = self._open()

        for signal, info in list(self._pending_longs.items()):
            fill_price = open_price + spread_half * tick_size
            self._open_longs[signal] = {
                "qty":         info["qty"],
                "entry_price": fill_price,
                "entry_time":  self.bars.index[self.i],
            }
        self._pending_longs.clear()

        for signal, info in list(self._pending_shorts.items()):
            fill_price = open_price - spread_half * tick_size
            self._open_shorts[signal] = {
                "qty":         info["qty"],
                "entry_price": fill_price,
                "entry_time":  self.bars.index[self.i],
            }
        self._pending_shorts.clear()

        self._update_position()

    # ── Stop/target check (called before strategy code each bar) ─────────────

    def _check_stops_and_targets(self):
        low  = self._low()
        high = self._high()
        close = self._close()

        if self._open_longs:
            # Check stops
            for sig, stop_price in list(self._stops.items()):
                if low <= stop_price and sig in self._open_longs:
                    lot = self._open_longs.pop(sig)
                    self._record_trade("Long", lot["entry_time"], lot["entry_price"],
                                       self.bars.index[self.i], stop_price, lot["qty"],
                                       note="Stop")
                    self._stops.pop(sig, None)
                    self._targets.pop(sig, None)
                    self._update_position()

            # Check targets
            for sig, tgt_price in list(self._targets.items()):
                if high >= tgt_price and sig in self._open_longs:
                    lot = self._open_longs.pop(sig)
                    self._record_trade("Long", lot["entry_time"], lot["entry_price"],
                                       self.bars.index[self.i], tgt_price, lot["qty"],
                                       note="Target")
                    self._targets.pop(sig, None)
                    self._stops.pop(sig, None)
                    self._update_position()

        if self._open_shorts:
            for sig, stop_price in list(self._stops.items()):
                if high >= stop_price and sig in self._open_shorts:
                    lot = self._open_shorts.pop(sig)
                    self._record_trade("Short", lot["entry_time"], lot["entry_price"],
                                       self.bars.index[self.i], stop_price, lot["qty"],
                                       note="Stop")
                    self._stops.pop(sig, None)
                    self._targets.pop(sig, None)
                    self._update_position()

            for sig, tgt_price in list(self._targets.items()):
                if low <= tgt_price and sig in self._open_shorts:
                    lot = self._open_shorts.pop(sig)
                    self._record_trade("Short", lot["entry_time"], lot["entry_price"],
                                       self.bars.index[self.i], tgt_price, lot["qty"],
                                       note="Target")
                    self._targets.pop(sig, None)
                    self._stops.pop(sig, None)
                    self._update_position()

    # ── Position sync helper ──────────────────────────────────────────────────

    def _update_position(self):
        if self._open_longs:
            total_qty   = sum(v["qty"] for v in self._open_longs.values())
            avg_price   = sum(v["entry_price"] * v["qty"]
                              for v in self._open_longs.values()) / total_qty
            self.position.market_position = "Long"
            self.position.quantity        = total_qty
            self.position.average_price   = avg_price
        elif self._open_shorts:
            total_qty   = sum(v["qty"] for v in self._open_shorts.values())
            avg_price   = sum(v["entry_price"] * v["qty"]
                              for v in self._open_shorts.values()) / total_qty
            self.position.market_position = "Short"
            self.position.quantity        = total_qty
            self.position.average_price   = avg_price
        else:
            self.position.market_position = "Flat"
            self.position.quantity        = 0
            self.position.average_price   = 0.0

    # ── Trade recorder ────────────────────────────────────────────────────────

    def _record_trade(self, direction, entry_time, entry_price,
                       exit_time, exit_price, qty, note=""):
        pv = self.spec.get("point_value", 1.0)
        if direction == "Long":
            pnl = (exit_price - entry_price) * qty * pv
        else:
            pnl = (entry_price - exit_price) * qty * pv
        tick_val = self.spec.get("tick_value", 0.01)
        cost = (self._commission * 2 + self._slippage_ticks * tick_val * 2) * qty
        pnl -= cost
        self._cum_pnl += pnl
        self.trades.append({
            "direction":   direction,
            "entry_time":  entry_time.isoformat(),
            "exit_time":   exit_time.isoformat(),
            "entry_price": round(entry_price, 5),
            "exit_price":  round(exit_price, 5),
            "qty":         qty,
            "pnl":         round(pnl, 2),
            "cum_pnl":     round(self._cum_pnl, 2),
            "note":        note,
        })


# ── Indicator computation ──────────────────────────────────────────────────────

def compute_indicators(bars: pd.DataFrame, indicators: dict, props: dict) -> dict:
    """
    Pre-compute indicator arrays aligned to bars index.
    `indicators` : {var_name: {type, params}}
    `props`      : {name: {default, ...}}  — used to resolve param expressions
    """
    closes = bars["close"].values.astype(float)
    highs  = bars["high"].values.astype(float)
    lows   = bars["low"].values.astype(float)

    # Always register raw price series so CrossAbove(Close, x) / CrossBelow work
    result = {
        "Close":  closes,
        "Open":   bars["open"].values.astype(float),
        "High":   highs,
        "Low":    lows,
    }

    for var_name, info in indicators.items():
        ind_type = info["type"].upper()
        params   = _resolve_params(info["params"], props)

        try:
            if ind_type in ("SMA",):
                result[var_name] = _sma(closes, params[0])
            elif ind_type in ("EMA",):
                result[var_name] = _ema(closes, params[0])
            elif ind_type in ("WMA",):
                result[var_name] = _wma(closes, params[0])
            elif ind_type == "ATR":
                result[var_name] = _atr(bars, params[0])
            elif ind_type == "RSI":
                result[var_name] = _rsi(closes, params[0])
            elif ind_type == "STDDEV":
                result[var_name] = _stddev(closes, params[0])
            elif ind_type in ("MAX",):
                result[var_name] = _rolling_max(highs, params[0])
            elif ind_type in ("MIN",):
                result[var_name] = _rolling_min(lows, params[0])
            elif ind_type in ("BOLLINGER", "BOLLINGERBANDS"):
                period  = params[0]
                num_std = params[1] if len(params) > 1 else 2
                middle  = _sma(closes, period)
                std     = _stddev(closes, period)
                result[var_name]              = middle          # bb → middle
                result[var_name + "_middle"]  = middle
                result[var_name + "_upper"]   = middle + num_std * std
                result[var_name + "_lower"]   = middle - num_std * std
            else:
                result[var_name] = np.zeros(len(closes))
        except Exception as e:
            result[var_name] = np.zeros(len(closes))

    return result


def _resolve_params(params_str: str, props: dict) -> list:
    parts = [p.strip() for p in params_str.split(",") if p.strip()]
    resolved = []
    for p in parts:
        if p in props:
            try:
                resolved.append(int(float(props[p]["default"])))
            except Exception:
                resolved.append(14)
        else:
            try:
                resolved.append(int(float(p)))
            except Exception:
                resolved.append(14)
    return resolved if resolved else [14]


# ── Indicator math ─────────────────────────────────────────────────────────────

def _sma(arr, period):
    n = len(arr)
    out = np.full(n, np.nan)
    for i in range(period - 1, n):
        out[i] = arr[i - period + 1: i + 1].mean()
    return out

def _ema(arr, period):
    out = np.full(len(arr), np.nan)
    k = 2.0 / (period + 1)
    out[period - 1] = arr[:period].mean()
    for i in range(period, len(arr)):
        out[i] = arr[i] * k + out[i - 1] * (1 - k)
    return out

def _wma(arr, period):
    out = np.full(len(arr), np.nan)
    weights = np.arange(1, period + 1, dtype=float)
    denom = weights.sum()
    for i in range(period - 1, len(arr)):
        out[i] = (arr[i - period + 1: i + 1] * weights).sum() / denom
    return out

def _atr(bars, period):
    closes = bars["close"].values.astype(float)
    highs  = bars["high"].values.astype(float)
    lows   = bars["low"].values.astype(float)
    n = len(closes)
    tr = np.zeros(n)
    for i in range(1, n):
        tr[i] = max(highs[i] - lows[i],
                    abs(highs[i] - closes[i - 1]),
                    abs(lows[i]  - closes[i - 1]))
    tr[0] = highs[0] - lows[0]
    return _sma(tr, period)

def _rsi(arr, period):
    n = len(arr)
    out = np.full(n, np.nan)
    if n < period + 1:
        return out
    delta = np.diff(arr, prepend=arr[0])
    gain = np.where(delta > 0, delta, 0.0)
    loss = np.where(delta < 0, -delta, 0.0)
    avg_gain = _sma(gain, period)
    avg_loss = _sma(loss, period)
    with np.errstate(divide='ignore', invalid='ignore'):
        rs = np.where(avg_loss == 0, 100, avg_gain / avg_loss)
        out = np.where(avg_loss == 0, 100, 100 - 100 / (1 + rs))
    return out

def _stddev(arr, period):
    out = np.full(len(arr), np.nan)
    for i in range(period - 1, len(arr)):
        out[i] = arr[i - period + 1: i + 1].std(ddof=1)
    return out

def _rolling_max(arr, period):
    out = np.full(len(arr), np.nan)
    for i in range(period - 1, len(arr)):
        out[i] = arr[i - period + 1: i + 1].max()
    return out

def _rolling_min(arr, period):
    out = np.full(len(arr), np.nan)
    for i in range(period - 1, len(arr)):
        out[i] = arr[i - period + 1: i + 1].min()
    return out


# ── Metrics calculation ────────────────────────────────────────────────────────

def calc_metrics(trades: list, bars: pd.DataFrame) -> dict:
    if not trades:
        return {"total_trades": 0, "net_pnl": 0, "win_rate": 0,
                "avg_win": 0, "avg_loss": 0, "max_drawdown": 0,
                "profit_factor": 0, "sharpe": 0}

    pnls       = [t["pnl"] for t in trades]
    wins       = [p for p in pnls if p > 0]
    losses     = [p for p in pnls if p <= 0]
    net_pnl    = sum(pnls)
    win_rate   = len(wins) / len(pnls) * 100
    avg_win    = (sum(wins) / len(wins)) if wins else 0
    avg_loss   = (sum(losses) / len(losses)) if losses else 0
    gross_profit = sum(wins)
    gross_loss   = abs(sum(losses))
    pf           = (gross_profit / gross_loss) if gross_loss else float("inf")

    # Max drawdown from equity curve
    cum = [t["cum_pnl"] for t in trades]
    peak = cum[0]
    max_dd = 0.0
    for v in cum:
        peak = max(peak, v)
        dd = peak - v
        max_dd = max(max_dd, dd)

    # Sharpe (simplified, using trade P&L)
    if len(pnls) > 1:
        mu  = np.mean(pnls)
        std = np.std(pnls, ddof=1)
        sharpe = (mu / std * np.sqrt(252)) if std > 0 else 0
    else:
        sharpe = 0

    return {
        "total_trades":  len(trades),
        "net_pnl":       round(net_pnl, 2),
        "win_rate":      round(win_rate, 1),
        "avg_win":       round(avg_win, 2),
        "avg_loss":      round(avg_loss, 2),
        "max_drawdown":  round(max_dd, 2),
        "profit_factor": round(pf, 2),
        "sharpe":        round(sharpe, 2),
        "total_wins":    len(wins),
        "total_losses":  len(losses),
        "gross_profit":  round(gross_profit, 2),
        "gross_loss":    round(gross_loss, 2),
    }


# ── Main backtest runner ───────────────────────────────────────────────────────

def run_backtest(bars: pd.DataFrame, indicators: dict, member_vars: dict,
                 props: dict, contract_spec: dict, translated_code: str,
                 commission: float = 0.0, slippage: int = 0,
                 fill_on_open: bool = False, spread_ticks: int = 0) -> dict:
    """
    Run the translated strategy code bar-by-bar.
    Returns dict with trades, metrics, equity curve.
    """
    sim = Simulator(bars, indicators, member_vars, props, contract_spec,
                    commission=commission, slippage_ticks=slippage,
                    fill_on_open=fill_on_open, spread_ticks=spread_ticks)

    min_bar = max((len(bars) // 100), 20)  # warm-up bars

    # Wrap translated code in a function so `return` statements work correctly
    func_lines = ["def _on_bar(sim, math, abs, max, min, round):"]
    for line in translated_code.split('\n'):
        func_lines.append("    " + line)
    func_src = '\n'.join(func_lines)

    namespace = {}
    try:
        exec(compile(func_src, '<strategy>', 'exec'), namespace)
    except SyntaxError as e:
        return {
            "trades": [], "metrics": calc_metrics([], bars), "equity": [0],
            "errors": [f"Syntax error in translated code: {e}\n\nTranslated code:\n{func_src}"],
            "log": [],
        }
    _on_bar = namespace['_on_bar']

    errors = []
    for i in range(len(bars)):
        sim.i = i
        if i < min_bar:
            sim.equity.append(0.0)
            continue

        # Fill pending entries from previous bar (fill_on_open mode)
        sim._fill_pending()

        # Check pending stops/targets from previous bar
        sim._check_stops_and_targets()

        # Run translated strategy code
        try:
            _on_bar(sim, math, abs, max, min, round)
        except Exception as e:
            if len(errors) < 5:
                errors.append(f"Bar {i} ({bars.index[i]}): {e}")

        sim.equity.append(sim._cum_pnl)

    # Force-close any open positions at last bar
    sim._pending_longs.clear()
    sim._pending_shorts.clear()
    if sim._open_longs:
        for sig in list(sim._open_longs.keys()):
            sim.exit_long(sig)
    if sim._open_shorts:
        for sig in list(sim._open_shorts.keys()):
            sim.exit_short(sig)

    metrics = calc_metrics(sim.trades, bars)
    equity  = sim.equity[::max(1, len(sim.equity) // 500)]  # downsample

    return {
        "trades":  sim.trades,
        "metrics": metrics,
        "equity":  equity,
        "errors":  errors,
        "log":     sim._log[:50],
    }
