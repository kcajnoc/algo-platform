"""
Parse MQL5 Expert Advisor (.mq5) code to extract structure:
  - input parameters  (input int Period = 14;)
  - OnInit body       (indicator handle assignments)
  - OnTick / OnBar body
  - Indicator handle definitions  (handle = iMA(...))
  - CopyBuffer array→handle mappings
"""
import re

# MQL5 iXxx function → our engine indicator type
IND_FUNC_MAP = {
    'IMA':         'MA',        # special: mode arg determines SMA/EMA/WMA
    'IATR':        'ATR',
    'IRSI':        'RSI',
    'IMACD':       'MACD',
    'IBANDS':      'BOLLINGER',
    'ISTOCHASTIC': 'STOCHASTICS',
    'ICCI':        'CCI',
    'IMOMENTUM':   'MOMENTUM',
    'IADX':        'ADX',
    'ISTDDEV':     'STDDEV',
}

MA_MODE_MAP = {
    'MODE_SMA': 'SMA', 'MODE_EMA': 'EMA',
    'MODE_SMMA': 'SMA', 'MODE_LWMA': 'WMA',
    '0': 'SMA', '1': 'EMA', '2': 'SMA', '3': 'WMA',
}

CTYPE_DEFAULTS = {
    'double': '0.0', 'float': '0.0',
    'int': '0', 'long': '0', 'bool': 'False',
    'string': '""', 'datetime': 'None',
}


# ── Public API ─────────────────────────────────────────────────────────────────

def parse_inputs(code: str) -> dict:
    """Extract  input int X = 10;  →  {X: {type, default}}"""
    props = {}
    pat = re.compile(r'\binput\s+(\w+)\s+(\w+)\s*=\s*([^;]+)\s*;', re.MULTILINE)
    for m in pat.finditer(code):
        ctype, name, default = m.group(1), m.group(2), m.group(3).strip()
        props[name] = {'type': ctype, 'default': _convert_default(default)}
    return props


def extract_on_init(code: str) -> str:
    return _extract_block(code, 'OnInit(')


def extract_on_tick(code: str) -> str:
    body = _extract_block(code, 'OnTick(')
    if not body:
        body = _extract_block(code, 'OnBar(')
    return body


def parse_indicator_handles(on_init_code: str, inputs: dict) -> dict:
    """
    Detect   fastHandle = iMA(_Symbol, _Period, FastPeriod, 0, MODE_SMA, PRICE_CLOSE);
    Returns  {handle_name: {type: 'SMA', params: '10'}}
    """
    handles = {}
    pat = re.compile(
        r'(\w+)\s*=\s*(i(?:MA|ATR|RSI|MACD|Bands|Stochastic|CCI|Momentum|ADX|StdDev))\s*\(([^)]*)\)\s*;',
        re.IGNORECASE
    )
    for m in pat.finditer(on_init_code):
        handle_name = m.group(1)
        func_key    = m.group(2).upper()          # e.g. 'IMA'
        args        = [a.strip() for a in m.group(3).split(',')]

        ind_type = None
        params   = '14'

        if func_key == 'IMA':
            # iMA(symbol, timeframe, period, ma_shift, ma_method, applied_price)
            ind_type = MA_MODE_MAP.get(args[4] if len(args) > 4 else 'MODE_SMA', 'SMA')
            params   = _resolve_period(args[2] if len(args) > 2 else '14', inputs)

        elif func_key == 'IATR':
            ind_type = 'ATR'
            params   = _resolve_period(args[2] if len(args) > 2 else '14', inputs)

        elif func_key == 'IRSI':
            ind_type = 'RSI'
            params   = _resolve_period(args[2] if len(args) > 2 else '14', inputs)

        elif func_key == 'IBANDS':
            ind_type = 'BOLLINGER'
            params   = _resolve_period(args[2] if len(args) > 2 else '20', inputs)

        elif func_key == 'IMACD':
            # iMACD(symbol, tf, fast, slow, signal, applied_price)
            ind_type = 'MACD'
            fast   = _resolve_period(args[2] if len(args) > 2 else '12', inputs)
            slow   = _resolve_period(args[3] if len(args) > 3 else '26', inputs)
            signal = _resolve_period(args[4] if len(args) > 4 else '9',  inputs)
            params = f'{fast},{slow},{signal}'

        elif func_key == 'ISTDDEV':
            ind_type = 'STDDEV'
            params   = _resolve_period(args[2] if len(args) > 2 else '14', inputs)

        elif func_key == 'ICCI':
            ind_type = 'CCI'
            params   = _resolve_period(args[2] if len(args) > 2 else '14', inputs)

        else:
            ind_type = IND_FUNC_MAP.get(func_key, func_key[1:])
            params   = _resolve_period(args[2] if len(args) > 2 else '14', inputs)

        if ind_type:
            handles[handle_name] = {'type': ind_type, 'params': params}

    return handles


def parse_copy_buffer_maps(on_tick_code: str) -> dict:
    """
    Detect  CopyBuffer(handle, bufIdx, start, count, array)
    Returns {array_name: (handle_name, buf_idx)}
    """
    buf_map = {}
    pat = re.compile(
        r'\bCopyBuffer\s*\(\s*(\w+)\s*,\s*(\d+)\s*,[^,]+,\s*[^,]+,\s*(\w+)\s*\)',
        re.IGNORECASE
    )
    for m in pat.finditer(on_tick_code):
        handle_name = m.group(1)
        buf_idx     = int(m.group(2))
        array_name  = m.group(3)
        buf_map[array_name] = (handle_name, buf_idx)
    return buf_map


def parse_all(code: str) -> dict:
    """Full parse pass — returns everything the engine needs."""
    clean       = re.sub(r'//[^\n]*', '', code)   # strip // comments
    inputs      = parse_inputs(code)
    on_init_raw = extract_on_init(clean)
    on_tick_raw = extract_on_tick(clean)
    handles     = parse_indicator_handles(on_init_raw, inputs)
    buf_to_handle = parse_copy_buffer_maps(on_tick_raw)

    # member_vars = all inputs (so engine sets them as sim.X attributes)
    member_vars = {
        name: {'type': info['type'], 'default': info['default'], 'is_indicator': False}
        for name, info in inputs.items()
    }

    return {
        'inputs':        inputs,
        'properties':    inputs,      # alias used by engine
        'member_vars':   member_vars,
        'indicators':    handles,     # {handle_name: {type, params}}
        'buf_to_handle': buf_to_handle,
        'on_tick_raw':   on_tick_raw,
        'on_init_raw':   on_init_raw, # kept so optimizer can re-resolve handles
    }


# ── Helpers ────────────────────────────────────────────────────────────────────

def _extract_block(code: str, keyword: str) -> str:
    idx = code.find(keyword)
    if idx == -1:
        return ''
    brace = code.find('{', idx)
    if brace == -1:
        return ''
    depth = 0
    for i in range(brace, len(code)):
        if code[i] == '{':
            depth += 1
        elif code[i] == '}':
            depth -= 1
            if depth == 0:
                return code[brace + 1: i]
    return ''


def _resolve_period(val: str, inputs: dict) -> str:
    """If val is an input name return its default value; else return val as-is."""
    v = val.strip()
    if v in inputs:
        return inputs[v]['default']
    return v


def _convert_default(val: str) -> str:
    v = val.strip().rstrip(';')
    for k, r in [('true', 'True'), ('false', 'False'), ('null', 'None'),
                 ('NULL', 'None'), ('EMPTY_VALUE', '0.0'),
                 ("DBL_MAX", "float('inf')"), ("DBL_MIN", "float('-inf')")]:
        v = v.replace(k, r)
    return v
