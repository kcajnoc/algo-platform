"""Compute backtest performance metrics from a list of trades and an equity curve."""
import math
from datetime import datetime


def compute_metrics(trades: list, equity_curve: list, capital: float, trading_days: int) -> dict:
    empty = {
        'total_trades': 0, 'net_pnl': 0, 'net_pnl_pct': 0,
        'win_rate': 0, 'won': 0, 'lost': 0,
        'avg_win': 0, 'avg_loss': 0, 'profit_factor': 0,
        'max_drawdown': 0, 'max_drawdown_dollar': 0,
        'sharpe': 0, 'sortino': 0, 'calmar': 0,
        'cagr': 0, 'var_95': 0, 'cvar_95': 0,
        'recovery_factor': 0, 'payoff_ratio': 0, 'expected_value': 0,
        'max_consec_wins': 0, 'max_consec_losses': 0,
        'avg_trade_duration': 0, 'gross_profit': 0, 'gross_loss': 0,
        'trading_days': trading_days,
    }
    if not trades:
        return empty

    pnls   = [t['pnl'] for t in trades]
    wins   = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    net_pnl = sum(pnls)
    total   = len(pnls)
    won     = len(wins)
    lost    = len(losses)

    gross_profit = sum(wins) if wins else 0
    gross_loss   = abs(sum(losses)) if losses else 1e-9

    avg_win  = gross_profit / won  if won  else 0
    avg_loss = sum(losses)  / lost if lost else 0   # negative

    win_rate      = (won / total * 100) if total else 0
    profit_factor = gross_profit / gross_loss

    # Max drawdown from equity curve
    values        = [e['value'] for e in equity_curve] if equity_curve else [capital]
    peak          = values[0]
    max_dd_pct    = 0.0
    max_dd_dollar = 0.0
    for v in values:
        if v > peak:
            peak = v
        dd_pct = (peak - v) / peak * 100 if peak > 0 else 0
        dd_dollar = peak - v
        if dd_pct    > max_dd_pct:    max_dd_pct    = dd_pct
        if dd_dollar > max_dd_dollar: max_dd_dollar = dd_dollar

    # Sharpe & Sortino from equity curve daily returns
    sharpe = sortino = 0.0
    if len(equity_curve) > 2:
        daily_returns = []
        prev = equity_curve[0]['value']
        for pt in equity_curve[1:]:
            r = (pt['value'] - prev) / prev if prev else 0
            daily_returns.append(r)
            prev = pt['value']
        n = len(daily_returns)
        if n > 0:
            mean_r = sum(daily_returns) / n
            var_r  = sum((r - mean_r) ** 2 for r in daily_returns) / n
            std_r  = math.sqrt(var_r) if var_r > 0 else 1e-9
            sharpe = (mean_r / std_r) * math.sqrt(252)
            # Sortino: downside deviation
            down = [r for r in daily_returns if r < 0]
            if down:
                down_dev = math.sqrt(sum(r ** 2 for r in down) / n)
                sortino  = (mean_r / down_dev) * math.sqrt(252) if down_dev > 0 else 0
            else:
                sortino = sharpe

    # CAGR
    cagr = 0.0
    if trading_days > 0 and capital > 0:
        years = trading_days / 252
        if years > 0:
            ratio = (capital + net_pnl) / capital
            if ratio > 0:
                cagr = (ratio ** (1 / years) - 1) * 100

    # Calmar = CAGR / max_drawdown_pct
    calmar = (cagr / max_dd_pct) if max_dd_pct > 0 else 0

    # VaR 95% (5th percentile of trade PnLs)
    sorted_pnls = sorted(pnls)
    var_idx = max(0, int(len(sorted_pnls) * 0.05) - 1)
    var_95  = sorted_pnls[var_idx] if sorted_pnls else 0

    # CVaR 95% = mean of PnLs at or below VaR
    below_var = [p for p in pnls if p <= var_95]
    cvar_95   = sum(below_var) / len(below_var) if below_var else 0

    # Recovery factor = net_pnl / max_drawdown_dollar
    recovery_factor = (net_pnl / max_dd_dollar) if max_dd_dollar > 0 else 0

    # Payoff ratio = avg_win / |avg_loss|
    payoff_ratio = (avg_win / abs(avg_loss)) if avg_loss != 0 else 0

    # Expected value = WR × avg_win + LR × avg_loss
    wr = win_rate / 100
    lr = 1 - wr
    expected_value = wr * avg_win + lr * avg_loss

    # Max consecutive wins / losses
    max_consec_wins = max_consec_losses = 0
    cur_wins = cur_losses = 0
    for p in pnls:
        if p > 0:
            cur_wins += 1; cur_losses = 0
        elif p < 0:
            cur_losses += 1; cur_wins = 0
        else:
            cur_wins = cur_losses = 0
        max_consec_wins   = max(max_consec_wins,   cur_wins)
        max_consec_losses = max(max_consec_losses, cur_losses)

    # Avg trade duration (minutes)
    durations = []
    for t in trades:
        try:
            entry = str(t.get('entry_time', ''))
            exit_ = str(t.get('exit_time',  ''))
            if entry and exit_:
                try:
                    e1 = datetime.fromisoformat(entry.replace('Z', '+00:00'))
                    e2 = datetime.fromisoformat(exit_.replace('Z', '+00:00'))
                except Exception:
                    e1 = datetime.strptime(entry[:16], '%Y-%m-%d %H:%M')
                    e2 = datetime.strptime(exit_[:16], '%Y-%m-%d %H:%M')
                durations.append((e2 - e1).total_seconds() / 60)
        except Exception:
            pass
    avg_trade_duration = sum(durations) / len(durations) if durations else 0

    return {
        'total_trades':        total,
        'net_pnl':             round(net_pnl, 2),
        'net_pnl_pct':         round(net_pnl / capital * 100, 2),
        'win_rate':            round(win_rate, 1),
        'won':                 won,
        'lost':                lost,
        'avg_win':             round(avg_win, 2),
        'avg_loss':            round(avg_loss, 2),
        'profit_factor':       round(profit_factor, 2),
        'max_drawdown':        round(max_dd_pct, 2),
        'max_drawdown_dollar': round(max_dd_dollar, 2),
        'sharpe':              round(sharpe, 2),
        'sortino':             round(sortino, 2),
        'calmar':              round(calmar, 2),
        'cagr':                round(cagr, 2),
        'var_95':              round(var_95, 2),
        'cvar_95':             round(cvar_95, 2),
        'recovery_factor':     round(recovery_factor, 2),
        'payoff_ratio':        round(payoff_ratio, 2),
        'expected_value':      round(expected_value, 2),
        'max_consec_wins':     max_consec_wins,
        'max_consec_losses':   max_consec_losses,
        'avg_trade_duration':  round(avg_trade_duration, 1),
        'gross_profit':        round(gross_profit, 2),
        'gross_loss':          round(gross_loss, 2),
        'trading_days':        trading_days,
    }
