"""Monte Carlo simulation for backtest trade sequences."""
import random


def run_monte_carlo(trades: list, capital: float, n: int = 1000) -> dict:
    """
    Shuffle trade order n times and compute equity curve percentiles.

    Returns:
        percentiles   : list of {idx, p5, p25, p50, p75, p95} sampled to 200 points
        final_equity  : p5/p25/p50/p75/p95 of final equity values
        max_drawdown  : p5/p25/p50/p75/p95 of max drawdown percentages
        prob_profit   : % of simulations ending above starting capital
        prob_ruin     : % of simulations where equity dropped below 50% of capital
    """
    empty_bands = {'p5': capital, 'p25': capital, 'p50': capital, 'p75': capital, 'p95': capital}
    if not trades:
        return {
            'percentiles':  [],
            'final_equity': empty_bands,
            'max_drawdown': {'p5': 0, 'p25': 0, 'p50': 0, 'p75': 0, 'p95': 0},
            'prob_profit':  0,
            'prob_ruin':    0,
        }

    pnls          = [t['pnl'] for t in trades]
    num_trades    = len(pnls)
    sample_points = min(200, num_trades + 1)
    ruin_threshold = capital * 0.5

    all_curves     = []
    final_equities = []
    max_drawdowns  = []
    profit_count   = 0
    ruin_count     = 0

    for _ in range(n):
        shuffled = pnls[:]
        random.shuffle(shuffled)

        equity = capital
        curve  = [capital]
        peak   = capital
        max_dd = 0.0
        ruined = False

        for pnl in shuffled:
            equity += pnl
            curve.append(equity)
            if equity > peak:
                peak = equity
            dd = (peak - equity) / peak * 100 if peak > 0 else 0
            if dd > max_dd:
                max_dd = dd
            if equity < ruin_threshold:
                ruined = True

        all_curves.append(curve)
        final_equities.append(equity)
        max_drawdowns.append(max_dd)
        if equity > capital:
            profit_count += 1
        if ruined:
            ruin_count += 1

    # Resample each curve to sample_points
    def resample(curve, points):
        if len(curve) <= points:
            return curve
        step = (len(curve) - 1) / (points - 1)
        return [curve[round(i * step)] for i in range(points)]

    sampled = [resample(c, sample_points) for c in all_curves]

    # Build percentile bands at each time point
    def _pct(lst, p):
        lst = sorted(lst)
        idx = max(0, min(len(lst) - 1, int(len(lst) * p / 100)))
        return round(lst[idx], 2)

    bands = []
    for j in range(sample_points):
        vals = sorted(s[j] for s in sampled if j < len(s))
        if not vals:
            continue
        m = len(vals)
        bands.append({
            'idx': j,
            'p5':  vals[max(0, int(m * 0.05))],
            'p25': vals[max(0, int(m * 0.25))],
            'p50': vals[max(0, int(m * 0.50))],
            'p75': vals[min(m - 1, int(m * 0.75))],
            'p95': vals[min(m - 1, int(m * 0.95))],
        })

    return {
        'percentiles': bands,
        'final_equity': {
            'p5':  _pct(final_equities, 5),
            'p25': _pct(final_equities, 25),
            'p50': _pct(final_equities, 50),
            'p75': _pct(final_equities, 75),
            'p95': _pct(final_equities, 95),
        },
        'max_drawdown': {
            'p5':  _pct(max_drawdowns, 5),
            'p25': _pct(max_drawdowns, 25),
            'p50': _pct(max_drawdowns, 50),
            'p75': _pct(max_drawdowns, 75),
            'p95': _pct(max_drawdowns, 95),
        },
        'prob_profit': round(profit_count / n * 100, 1),
        'prob_ruin':   round(ruin_count   / n * 100, 1),
    }
