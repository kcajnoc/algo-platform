"""
Parse NinjaScript C# strategy code to extract structure:
  - Input properties ([NinjaScriptProperty])
  - Private member variables
  - Indicator declarations (SMA, ATR, EMA, RSI, etc.)
  - OnBarUpdate body
  - DataLoaded indicator initializations
"""

import re


# ── Known NinjaTrader indicator types ──────────────────────────────────────────
INDICATOR_TYPES = {
    "SMA", "EMA", "WMA", "HMA", "DEMA", "TEMA",
    "ATR", "RSI", "MACD", "Stochastics", "ADX", "CCI",
    "BollingerBands", "Bollinger", "ROC", "Momentum",
    "MAX", "MIN", "StdDev", "LinReg", "VWAP",
}

# NT type → Python default value
CSHARP_DEFAULTS = {
    "double":  "0.0",
    "float":   "0.0",
    "int":     "0",
    "long":    "0",
    "bool":    "False",
    "string":  '""',
    "DateTime":"None",
}


def parse_properties(code: str) -> dict:
    """Extract [NinjaScriptProperty] inputs with their defaults."""
    props = {}
    pattern = re.compile(
        r'\[NinjaScriptProperty\][^[]*?'
        r'public\s+(\w+)\s+(\w+)\s*\{[^}]*\}\s*=\s*([^;]+);',
        re.DOTALL
    )
    for m in pattern.finditer(code):
        ctype, name, default = m.group(1), m.group(2), m.group(3).strip()
        props[name] = {"type": ctype, "default": _convert_default(ctype, default)}
    return props


_INDICATOR_TYPES_UPPER = {t.upper() for t in INDICATOR_TYPES}


def parse_member_vars(code: str) -> dict:
    """Extract private field declarations from the class body."""
    vars_ = {}
    # Match:  private SMA smaShort;  or  private double orHigh = 0;
    # Also:   private double orHigh = 0, orLow = double.MaxValue;
    pattern = re.compile(
        r'^\s*private\s+(\w+)\s+(.+?)\s*;',
        re.MULTILINE
    )
    for m in pattern.finditer(code):
        ctype = m.group(1)
        decls = m.group(2)
        # Split by comma for multi-declarations
        for part in decls.split(","):
            part = part.strip()
            if "=" in part:
                vname, val = part.split("=", 1)
                vname = vname.strip()
                val = _convert_default(ctype, val.strip())
            else:
                vname = part.strip()
                val = _convert_default(ctype, None)
            if vname and re.match(r'^[a-zA-Z_]\w*$', vname):
                vars_[vname] = {"type": ctype, "default": val,
                                "is_indicator": ctype.upper() in _INDICATOR_TYPES_UPPER}
    return vars_


def parse_indicators(code: str) -> dict:
    """
    Extract indicator initializations from DataLoaded / SetDefaults:
      smaShort = SMA(SMA_Short);
      atr = ATR(ATR_Period);
    Returns: {var_name: {indicator_type, params_str}}
    """
    indicators = {}
    # Match:  varName = INDICATOR(args);
    ind_type_pattern = "|".join(INDICATOR_TYPES)
    pattern = re.compile(
        rf'(\w+)\s*=\s*({ind_type_pattern})\s*\(([^)]*)\)\s*;',
        re.IGNORECASE
    )
    for m in pattern.finditer(code):
        var_name = m.group(1)
        ind_type = m.group(2).upper()   # normalise → always uppercase
        params   = m.group(3).strip()
        indicators[var_name] = {"type": ind_type, "params": params}
    return indicators


def extract_block(code: str, start_keyword: str) -> str:
    """
    Find the first occurrence of start_keyword and extract the
    content of its { ... } block (handles nested braces).
    """
    idx = code.find(start_keyword)
    if idx == -1:
        return ""
    brace_start = code.find("{", idx)
    if brace_start == -1:
        return ""
    depth = 0
    for i in range(brace_start, len(code)):
        if code[i] == "{":
            depth += 1
        elif code[i] == "}":
            depth -= 1
            if depth == 0:
                return code[brace_start + 1: i]
    return ""


def extract_on_bar_update(code: str) -> str:
    return extract_block(code, "OnBarUpdate")


def extract_data_loaded(code: str) -> str:
    """Extract content of State == State.DataLoaded block."""
    on_state = extract_block(code, "OnStateChange")
    if not on_state:
        return ""
    return extract_block(on_state, "State.DataLoaded")


def parse_all(code: str) -> dict:
    """Full parse pass — returns everything the engine needs."""
    # Strip // line comments so comment text doesn't confuse block extraction
    clean = re.sub(r'//[^\n]*', '', code)

    props      = parse_properties(code)
    member_vars = parse_member_vars(code)
    indicators = parse_indicators(code)
    on_bar_raw = extract_on_bar_update(clean)
    data_loaded = extract_data_loaded(clean)

    # Merge prop names into member_vars so translator knows they're self.X
    for name, info in props.items():
        if name not in member_vars:
            member_vars[name] = {"type": info["type"], "default": info["default"],
                                 "is_indicator": False}

    return {
        "properties":    props,
        "member_vars":   member_vars,
        "indicators":    indicators,
        "on_bar_raw":    on_bar_raw,
        "data_loaded":   data_loaded,
    }


# ── Helpers ────────────────────────────────────────────────────────────────────

def _convert_default(ctype: str, val) -> str:
    if val is None:
        return CSHARP_DEFAULTS.get(ctype, "None")
    v = val.strip().rstrip(";")
    # Known constants
    replacements = {
        "double.MaxValue": "float('inf')",
        "double.MinValue": "float('-inf')",
        "int.MaxValue":    "999999999",
        "true":            "True",
        "false":           "False",
        "null":            "None",
    }
    for k, r in replacements.items():
        v = v.replace(k, r)
    return v
