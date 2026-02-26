"""
AlphaTest — Backtester API
FastAPI backend serving the React frontend.
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Any
import traceback
import copy
from itertools import product as iproduct

from data_provider import get_bars, get_contract_spec, parse_csv_data
from parser import parse_all
from translator import translate
from mql5_parser import parse_all as mql5_parse_all
from mql5_translator import translate_mql5
from engine import compute_indicators, run_backtest
from builder_engine import run_builder_strategy
from metrics import compute_metrics
from monte_carlo import run_monte_carlo

app = FastAPI(title="AlphaTest")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:4173", "*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request model ─────────────────────────────────────────────────────────────

class BacktestRequest(BaseModel):
    mode:         str             # 'code' | 'mql5' | 'builder'
    symbol:       str   = "YM"
    interval:     str   = "5m"
    start:        str   = "2025-12-01"
    end:          str   = "2026-02-25"
    capital:      float = 100_000
    commission:   float = 0.0    # USD per side per contract
    slippage:     int   = 0      # ticks per side
    fill_on_open: bool  = False  # fill at next bar's open
    spread_ticks: int   = 0      # half-spread ticks per side
    walk_forward: bool  = False  # enable walk-forward analysis
    wf_split:     float = 0.70   # IS fraction (0–1)
    code:         Optional[str] = None
    strategy:     Optional[Any] = None
    csv_data:     Optional[str] = None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _normalise_trades(raw_trades: list) -> list:
    return [{
        "entry_time":  t.get("entry_time", ""),
        "exit_time":   t.get("exit_time",  ""),
        "direction":   t.get("direction",  ""),
        "entry_price": t.get("entry_price", 0),
        "exit_price":  t.get("exit_price",  0),
        "size":        t.get("qty", t.get("size", 1)),
        "pnl":         t.get("pnl", 0),
        "exit_reason": t.get("note", t.get("exit_reason", "")),
    } for t in raw_trades]


def _build_equity_curve(equity_pnl, capital, df):
    """Convert engine's cumulative PnL list into dated portfolio-value list."""
    step = max(1, len(df) // max(len(equity_pnl), 1))
    return [{
        "date":  str(df.index[min(j * step, len(df) - 1)])[:16],
        "value": round(capital + pnl, 2),
    } for j, pnl in enumerate(equity_pnl)]


def _run_code_on_df(df, req, spec, parsed, translated):
    """Run code-mode backtest on a specific df slice."""
    inds   = compute_indicators(df, parsed['indicators'], parsed['properties'])
    result = run_backtest(
        df, inds, parsed['member_vars'], parsed['properties'], spec, translated,
        commission=req.commission, slippage=req.slippage,
        fill_on_open=req.fill_on_open, spread_ticks=req.spread_ticks,
    )
    return result


def _run_builder_on_df(df, req):
    """Run builder-mode backtest on a specific df slice."""
    return run_builder_strategy(
        req.strategy, df,
        fill_on_open=req.fill_on_open,
        spread_ticks=req.spread_ticks,
        capital=req.capital,
    )


def _slice_metrics(df_slice, raw_trades, equity_pnl, req, builder_result=None):
    """Normalise + equity curve + metrics for a df slice."""
    normalised   = _normalise_trades(raw_trades)
    trading_days = int(df_slice.index.normalize().nunique())
    if equity_pnl is not None:
        equity_curve = _build_equity_curve(equity_pnl, req.capital, df_slice)
    else:
        equity_curve = builder_result.get('equity_curve', []) if builder_result else []
    metrics = compute_metrics(normalised, equity_curve, req.capital, trading_days)
    return metrics


# ── Backtest endpoint ─────────────────────────────────────────────────────────

@app.post("/backtest")
async def backtest(req: BacktestRequest):
    try:
        # 1. Fetch market data
        if req.csv_data:
            df, ticker = parse_csv_data(req.csv_data, req.symbol)
        else:
            df, ticker = get_bars(req.symbol, req.interval, req.start, req.end)
        spec         = get_contract_spec(ticker)
        trading_days = int(df.index.normalize().nunique())

        trades       = []
        equity_pnl   = None
        builder_res  = None
        parsed       = None
        translated   = None

        # 2a. NinjaScript mode ────────────────────────────────────────────────
        if req.mode == 'code':
            if not req.code or not req.code.strip():
                raise HTTPException(400, "No NinjaScript code provided")

            parsed = parse_all(req.code)

            indicator_names  = list(parsed['indicators'].keys())
            prop_names       = list(parsed['properties'].keys())
            member_var_names = [
                k for k, v in parsed['member_vars'].items()
                if not v.get('is_indicator')
            ]

            translated = translate(
                parsed['on_bar_raw'],
                member_var_names,
                indicator_names,
                prop_names,
            )

            result     = _run_code_on_df(df, req, spec, parsed, translated)
            trades     = result['trades']
            equity_pnl = result['equity']

            if result.get('errors'):
                return {"error": "\n".join(result['errors'][:3])}

        # 2b. MQL5 mode ───────────────────────────────────────────────────────
        elif req.mode == 'mql5':
            if not req.code or not req.code.strip():
                raise HTTPException(400, "No MQL5 code provided")

            parsed = mql5_parse_all(req.code)

            translated = translate_mql5(parsed)

            result     = _run_code_on_df(df, req, spec, parsed, translated)
            trades     = result['trades']
            equity_pnl = result['equity']

            if result.get('errors'):
                return {"error": "\n".join(result['errors'][:3])}

        # 2c. No-code builder mode ─────────────────────────────────────────────
        elif req.mode == 'builder':
            if not req.strategy:
                raise HTTPException(400, "No strategy config provided")

            builder_res = _run_builder_on_df(df, req)
            trades      = builder_res['trades']

        else:
            raise HTTPException(400, f"Unknown mode: {req.mode}")

        # 3. Normalise trades ─────────────────────────────────────────────────
        normalised = _normalise_trades(trades)

        # 4. Build equity curve ────────────────────────────────────────────────
        if equity_pnl is not None:
            equity_curve = _build_equity_curve(equity_pnl, req.capital, df)
        else:
            equity_curve = builder_res.get('equity_curve', [])

        # 5. Compute metrics ───────────────────────────────────────────────────
        metrics = compute_metrics(normalised, equity_curve, req.capital, trading_days)

        # 6. Monte Carlo (always run) ──────────────────────────────────────────
        mc_result = run_monte_carlo(normalised, req.capital, n=1000)

        # 7. Walk-forward analysis (optional) ─────────────────────────────────
        wf_result = None
        if req.walk_forward and len(df) > 10:
            split_idx = max(5, int(len(df) * req.wf_split))
            df_is  = df.iloc[:split_idx]
            df_oos = df.iloc[split_idx:]

            if len(df_is) > 5 and len(df_oos) > 5:
                try:
                    if req.mode in ('code', 'mql5'):
                        res_is  = _run_code_on_df(df_is,  req, spec, parsed, translated)
                        res_oos = _run_code_on_df(df_oos, req, spec, parsed, translated)
                        is_metrics  = _slice_metrics(df_is,  res_is['trades'],  res_is['equity'],  req)
                        oos_metrics = _slice_metrics(df_oos, res_oos['trades'], res_oos['equity'], req)
                    else:
                        res_is  = _run_builder_on_df(df_is,  req)
                        res_oos = _run_builder_on_df(df_oos, req)
                        is_metrics  = _slice_metrics(df_is,  res_is['trades'],  None, req, builder_result=res_is)
                        oos_metrics = _slice_metrics(df_oos, res_oos['trades'], None, req, builder_result=res_oos)

                    is_ret  = is_metrics['net_pnl_pct']
                    oos_ret = oos_metrics['net_pnl_pct']
                    wf_efficiency = round((oos_ret / is_ret * 100) if is_ret != 0 else 0, 1)

                    wf_result = {
                        'is_metrics':    is_metrics,
                        'oos_metrics':   oos_metrics,
                        'wf_efficiency': wf_efficiency,
                        'is_date_range':  f"{str(df_is.index[0])[:10]} → {str(df_is.index[-1])[:10]}",
                        'oos_date_range': f"{str(df_oos.index[0])[:10]} → {str(df_oos.index[-1])[:10]}",
                    }
                except Exception as wf_err:
                    wf_result = {'error': str(wf_err)}

        response = {
            "trades":       normalised,
            "equity_curve": equity_curve,
            "metrics":      metrics,
            "monte_carlo":  mc_result,
            "symbol":       ticker,
            "bars":         len(df),
            "date_from":    str(df.index[0])[:10],
            "date_to":      str(df.index[-1])[:10],
        }
        if wf_result is not None:
            response["walk_forward"] = wf_result

        return response

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, str(e))


# ── Parse params endpoint ─────────────────────────────────────────────────────

class ParseParamsRequest(BaseModel):
    mode: str
    code: str = ""

_NUMERIC_CTYPES = {'int', 'double', 'float', 'long', 'Int32', 'Int64', 'Double', 'Float'}

@app.post("/parse_params")
async def parse_params_endpoint(req: ParseParamsRequest):
    try:
        if req.mode == 'code':
            parsed = parse_all(req.code)
            params = parsed['properties']
        elif req.mode == 'mql5':
            parsed = mql5_parse_all(req.code)
            params = parsed['inputs']
        else:
            raise HTTPException(400, f"parse_params not supported for mode: {req.mode}")

        result = []
        for name, info in params.items():
            ctype   = info.get('type', 'double')
            default = info.get('default', '0')
            is_int  = ctype.lower() in ('int', 'long', 'int32', 'int64')
            try:
                def_val = float(default)
            except (ValueError, TypeError):
                continue  # skip non-numeric params
            result.append({
                'name':    name,
                'type':    ctype,
                'default': def_val,
                'is_int':  is_int,
            })
        return {"params": result}
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, str(e))


# ── Optimise endpoint ─────────────────────────────────────────────────────────

class OptimizeParam(BaseModel):
    name:   str
    values: list  # numeric values to try

class OptimizeRequest(BaseModel):
    mode:         str
    symbol:       str   = "YM"
    interval:     str   = "5m"
    start:        str   = "2025-12-01"
    end:          str   = "2026-02-25"
    capital:      float = 100_000
    commission:   float = 0.0
    slippage:     int   = 0
    fill_on_open: bool  = False
    spread_ticks: int   = 0
    code:         str   = ""
    csv_data:     Optional[str] = None
    opt_params:   list[OptimizeParam] = []
    sort_by:      str   = "net_pnl"


@app.post("/optimize")
async def optimize(req: OptimizeRequest):
    try:
        if not req.code.strip():
            raise HTTPException(400, "No code provided")
        if not req.opt_params:
            raise HTTPException(400, "No optimization parameters specified")

        # 1. Fetch data (once)
        if req.csv_data:
            df, ticker = parse_csv_data(req.csv_data, req.symbol)
        else:
            df, ticker = get_bars(req.symbol, req.interval, req.start, req.end)
        spec         = get_contract_spec(ticker)
        trading_days = int(df.index.normalize().nunique())

        # 2. Parse + translate code (once)
        if req.mode == 'code':
            parsed     = parse_all(req.code)
            indicator_names  = list(parsed['indicators'].keys())
            prop_names       = list(parsed['properties'].keys())
            member_var_names = [k for k, v in parsed['member_vars'].items() if not v.get('is_indicator')]
            translated = translate(parsed['on_bar_raw'], member_var_names, indicator_names, prop_names)
        elif req.mode == 'mql5':
            parsed     = mql5_parse_all(req.code)
            translated = translate_mql5(parsed)
        else:
            raise HTTPException(400, f"Optimization not supported for mode: {req.mode}")

        # 3. Build parameter grid
        param_names  = [p.name for p in req.opt_params]
        param_values = [p.values for p in req.opt_params]
        combos       = list(iproduct(*param_values))

        if len(combos) > 500:
            raise HTTPException(400,
                f"Too many combinations ({len(combos)}). Reduce ranges to ≤ 500 total.")

        # 4. Grid search
        results = []
        for combo in combos:
            mod = copy.deepcopy(parsed)

            # Override param values in properties + member_vars
            for name, val in zip(param_names, combo):
                str_val = str(int(val)) if isinstance(val, float) and val == int(val) else str(val)
                if name in mod['properties']:
                    mod['properties'][name] = {**mod['properties'][name], 'default': str_val}
                if name in mod.get('member_vars', {}):
                    mod['member_vars'][name] = {**mod['member_vars'][name], 'default': str_val}

            # MQL5: re-resolve indicator handles with updated inputs
            if req.mode == 'mql5':
                from mql5_parser import parse_indicator_handles as _ph
                new_handles = _ph(mod.get('on_init_raw', ''), mod['properties'])
                if new_handles:
                    mod['indicators'] = new_handles

            try:
                result    = _run_code_on_df(df, req, spec, mod, translated)
                normalised = _normalise_trades(result['trades'])
                equity    = _build_equity_curve(result['equity'], req.capital, df)
                metrics   = compute_metrics(normalised, equity, req.capital, trading_days)
                results.append({
                    'params':       dict(zip(param_names, combo)),
                    'metrics':      metrics,
                    'trade_count':  len(normalised),
                })
            except Exception:
                results.append({
                    'params':      dict(zip(param_names, combo)),
                    'metrics':     None,
                    'trade_count': 0,
                    'error':       True,
                })

        # Sort by chosen metric (descending)
        results.sort(
            key=lambda r: r['metrics'].get(req.sort_by, float('-inf')) if r['metrics'] else float('-inf'),
            reverse=True,
        )

        return {
            'results':     results,
            'param_names': param_names,
            'sort_by':     req.sort_by,
            'total':       len(combos),
        }

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, str(e))


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok"}
