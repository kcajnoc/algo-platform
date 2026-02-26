"""
No-code strategy builder → executable Python strategy function.
Converts the JSON config from the frontend into a runnable strategy.
"""

INDICATOR_IMPORTS = {
    'SMA': 'import pandas as pd',
    'EMA': 'import pandas as pd',
    'ATR': 'import pandas as pd',
    'RSI': 'import pandas as pd',
}

def build_strategy_code(config: dict) -> str:
    """
    Generate a Python strategy function from the no-code builder config.
    The function signature is: on_bar(i, df, state) where:
      - i     = current bar index
      - df    = OHLCV DataFrame
      - state = dict carrying strategy state across bars
    """
    long_conds  = config.get('long_conditions',  [])
    short_conds = config.get('short_conditions', [])
    exits       = config.get('exits', {})

    stop_type  = exits.get('stop_type',  'Points')
    stop_val   = float(exits.get('stop_value', 100))
    tp_type    = exits.get('tp_type',    'R Multiple')
    tp_val     = float(exits.get('tp_value', 1.5))
    eod_exit   = exits.get('eod_exit',   True)
    eod_time   = exits.get('eod_time',   '15:45')

    lines = [
        "import math",
        "",
        "def _ind_val(df, ind, period, i):",
        "    if ind == 'SMA':  return df['close'].iloc[max(0,i-period+1):i+1].mean()",
        "    if ind == 'EMA':  return df['close'].iloc[max(0,i-period+1):i+1].ewm(span=period,adjust=False).mean().iloc[-1]",
        "    if ind == 'ATR':",
        "        import numpy as _np",
        "        if i < 1: return float(df['high'].iloc[i] - df['low'].iloc[i])",
        "        start   = max(1, i - period)",
        "        hi      = df['high'].iloc[start:i+1].values.astype(float)",
        "        lo      = df['low'].iloc[start:i+1].values.astype(float)",
        "        prev_cl = df['close'].iloc[start-1:i].values.astype(float)",
        "        tr = _np.maximum(hi - lo, _np.maximum(_np.abs(hi - prev_cl), _np.abs(lo - prev_cl)))",
        "        return float(tr.mean()) if len(tr) > 0 else 0.0",
        "    if ind == 'RSI':",
        "        import numpy as _np",
        "        start  = max(0, i - period * 2)",
        "        closes = df['close'].iloc[start:i+1].values.astype(float)",
        "        if len(closes) < 2: return 50.0",
        "        delta  = _np.diff(closes)",
        "        gains  = _np.where(delta > 0, delta, 0.0)",
        "        losses = _np.where(delta < 0, -delta, 0.0)",
        "        avg_gain = gains[-period:].mean() if len(gains) >= period else gains.mean()",
        "        avg_loss = losses[-period:].mean() if len(losses) >= period else losses.mean()",
        "        if avg_loss == 0: return 100.0",
        "        return 100.0 - (100.0 / (1.0 + avg_gain / avg_loss))",
        "    if ind == 'Close': return float(df['close'].iloc[i])",
        "    if ind == 'Open':  return float(df['open'].iloc[i])",
        "    if ind == 'High':  return float(df['high'].iloc[i])",
        "    if ind == 'Low':   return float(df['low'].iloc[i])",
        "    return 0.0",
        "",
        "def _prev_val(df, ind, period, i):",
        "    return _ind_val(df, ind, period, max(0, i-1))",
        "",
        "def on_bar(i, df, state, capital):",
        "    if i < 50: return state",
        "    close  = float(df['close'].iloc[i])",
        "    high   = float(df['high'].iloc[i])",
        "    low    = float(df['low'].iloc[i])",
        "    bar_dt = df.index[i]",
        "    t      = bar_dt.time() if hasattr(bar_dt, 'time') else None",
        "",
    ]

    # EOD exit logic
    if eod_exit:
        h, m_str = eod_time.split(':')
        lines += [
            f"    # EOD exit",
            f"    if t and t.hour >= {int(h)} and t.minute >= {int(m_str)}:",
            f"        if state.get('position'):",
            f"            entry = state['entry_price']",
            f"            pnl   = (close - entry) * state['direction'] * state['size']",
            f"            state['trades'].append({{",
            f"                'entry_time':  state['entry_time'],",
            f"                'exit_time':   str(bar_dt),",
            f"                'direction':   'Long' if state['direction'] == 1 else 'Short',",
            f"                'entry_price': entry,",
            f"                'exit_price':  close,",
            f"                'size':        state['size'],",
            f"                'pnl':         round(pnl, 2),",
            f"                'exit_reason': 'EOD',",
            f"            }})",
            f"            state['equity'] += pnl",
            f"            state['position'] = False",
            f"        return state",
            "",
        ]

    # Stop / TP management
    lines += [
        "    # Manage open position",
        "    if state.get('position'):",
        "        entry  = state['entry_price']",
        "        stop   = state['stop_price']",
        "        tp     = state['tp_price']",
        "        dir_   = state['direction']",
        "        exited = False",
        "        reason = ''",
        "        exit_p = close",
        "        if dir_ == 1:",
        "            if low <= stop:  exit_p = stop;  reason = 'Stop Loss'; exited = True",
        "            elif high >= tp: exit_p = tp;    reason = 'Take Profit'; exited = True",
        "        else:",
        "            if high >= stop: exit_p = stop;  reason = 'Stop Loss'; exited = True",
        "            elif low <= tp:  exit_p = tp;    reason = 'Take Profit'; exited = True",
        "        if exited:",
        "            pnl = (exit_p - entry) * dir_ * state['size']",
        "            state['trades'].append({",
        "                'entry_time':  state['entry_time'],",
        "                'exit_time':   str(bar_dt),",
        "                'direction':   'Long' if dir_ == 1 else 'Short',",
        "                'entry_price': entry,",
        "                'exit_price':  exit_p,",
        "                'size':        state['size'],",
        "                'pnl':         round(pnl, 2),",
        "                'exit_reason': reason,",
        "            })",
        "            state['equity'] += pnl",
        "            state['position'] = False",
        "        return state",
        "",
    ]

    # Build condition evaluators
    def cond_expr(cond):
        op   = cond.get('operator', '>')
        indA = cond.get('indA', 'Close')
        pA   = int(cond.get('periodA', 14))
        indB = cond.get('indB', 'Close')
        pB   = int(cond.get('periodB', 14))
        val  = cond.get('value', '')

        a_cur  = f"_ind_val(df, '{indA}', {pA}, i)"
        a_prev = f"_prev_val(df, '{indA}', {pA}, i)"

        if val != '' and op in ('>', '<', '>=', '<='):
            return f"{a_cur} {op} {val}"
        if op == 'crosses_above':
            b_cur  = f"_ind_val(df, '{indB}', {pB}, i)"
            b_prev = f"_prev_val(df, '{indB}', {pB}, i)"
            return f"({a_cur} > {b_cur} and {a_prev} <= {b_prev})"
        if op == 'crosses_below':
            b_cur  = f"_ind_val(df, '{indB}', {pB}, i)"
            b_prev = f"_prev_val(df, '{indB}', {pB}, i)"
            return f"({a_cur} < {b_cur} and {a_prev} >= {b_prev})"
        b_cur = f"_ind_val(df, '{indB}', {pB}, i)"
        return f"{a_cur} {op} {b_cur}"

    def build_entry(conds, direction):
        if not conds:
            return "    False"
        return "    " + " and ".join(f"({cond_expr(c)})" for c in conds)

    # Stop & TP calculation helper
    def stop_tp_code(direction):
        d = 1 if direction == 'long' else -1
        lines = []
        atr_period = 14

        if stop_type == 'ATR Multiple':
            lines.append(f"        atr_v = _ind_val(df, 'ATR', {atr_period}, i)")
            lines.append(f"        stop_p = close - {d} * atr_v * {stop_val}")
        elif stop_type == 'Percent':
            lines.append(f"        stop_p = close * (1 - {d} * {stop_val}/100)")
        else:  # Points
            lines.append(f"        stop_p = close - {d} * {stop_val}")

        r = "abs(close - stop_p)"
        if tp_type == 'ATR Multiple':
            lines.append(f"        atr_v2 = _ind_val(df, 'ATR', {atr_period}, i)")
            lines.append(f"        tp_p   = close + {d} * atr_v2 * {tp_val}")
        elif tp_type == 'Points':
            lines.append(f"        tp_p = close + {d} * {tp_val}")
        else:  # R Multiple
            lines.append(f"        tp_p = close + {d} * {r} * {tp_val}")

        return "\n".join(lines)

    # Long entry block
    long_expr = " and ".join(f"({cond_expr(c)})" for c in long_conds) if long_conds else "False"
    lines += [
        "    # Long entry",
        f"    if not state.get('position') and ({long_expr}):",
        f"        {stop_tp_code('long').strip()}",
        "        state['position']    = True",
        "        state['direction']   = 1",
        "        state['entry_price'] = close",
        "        state['stop_price']  = stop_p",
        "        state['tp_price']    = tp_p",
        "        state['size']        = 1",
        "        state['entry_time']  = str(bar_dt)",
        "",
    ]

    # Short entry block
    short_expr = " and ".join(f"({cond_expr(c)})" for c in short_conds) if short_conds else "False"
    lines += [
        "    # Short entry",
        f"    if not state.get('position') and ({short_expr}):",
        f"        {stop_tp_code('short').strip()}",
        "        state['position']    = True",
        "        state['direction']   = -1",
        "        state['entry_price'] = close",
        "        state['stop_price']  = stop_p",
        "        state['tp_price']    = tp_p",
        "        state['size']        = 1",
        "        state['entry_time']  = str(bar_dt)",
        "",
        "    return state",
    ]

    return "\n".join(lines)


def run_builder_strategy(config: dict, df, fill_on_open: bool = False, spread_ticks: int = 0, capital: float = 100_000) -> dict:
    """Run the no-code strategy against a DataFrame, return trades + equity curve."""
    code = build_strategy_code(config)
    ns = {}
    exec(compile(code, '<builder_strategy>', 'exec'), ns)
    on_bar = ns['on_bar']

    initial_capital = float(capital)
    state = {
        'position':      False,
        'direction':     0,
        'entry_price':   0,
        'stop_price':    0,
        'tp_price':      0,
        'size':          1,
        'entry_time':    None,
        'trades':        [],
        'equity':        float(initial_capital),
        'pending_fill':  None,   # {direction, stop_price, tp_price, size}
    }

    equity_curve = []
    for i in range(len(df)):
        # Fill pending entry at this bar's open (fill_on_open mode)
        if fill_on_open and state.get('pending_fill') and not state['position']:
            pf = state['pending_fill']
            open_price = float(df['open'].iloc[i])
            state['position']    = True
            state['direction']   = pf['direction']
            state['entry_price'] = open_price
            state['stop_price']  = pf['stop_price']
            state['tp_price']    = pf['tp_price']
            state['size']        = pf['size']
            state['entry_time']  = str(df.index[i])
            state['pending_fill'] = None

        prev_pos = state.get('position')
        state = on_bar(i, df, state, initial_capital)

        # Intercept new entry: if fill_on_open, defer fill to next bar
        if fill_on_open and not prev_pos and state.get('position'):
            state['pending_fill'] = {
                'direction':  state['direction'],
                'stop_price': state['stop_price'],
                'tp_price':   state['tp_price'],
                'size':       state['size'],
            }
            state['position']    = False
            state['direction']   = 0
            state['entry_price'] = 0

        if i % 10 == 0 or i == len(df) - 1:
            equity_curve.append({
                'date':  str(df.index[i])[:16],
                'value': round(state['equity'], 2),
            })

    return {'trades': state['trades'], 'equity_curve': equity_curve}
