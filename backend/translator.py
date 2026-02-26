"""
Translate NinjaScript C# OnBarUpdate body → executable Python.
"""

import re


def translate(raw_cs: str, member_var_names: list, indicator_names: list,
              prop_names: list) -> str:
    code = raw_cs
    code = _apply_substitutions(code, member_var_names, indicator_names, prop_names)
    code = _convert_blocks(code)
    return code


# ── Substitution pass ──────────────────────────────────────────────────────────

def _apply_substitutions(code: str, member_vars: list, indicators: list,
                          props: list) -> str:
    # C# interpolated strings  $"..." → Python f"..."
    code = re.sub(r'\$"', 'f"', code)

    # Comments
    code = re.sub(r'//(.*)', r'#\1', code)
    code = re.sub(r'/\*.*?\*/', '', code, flags=re.DOTALL)

    # Logic operators
    code = re.sub(r'&&', ' and ', code)
    code = re.sub(r'\|\|', ' or ', code)
    code = re.sub(r'(?<![=!<>])!\s*(?!=)', ' not ', code)

    # Math
    code = re.sub(r'Math\.Abs\b',     'abs',        code)
    code = re.sub(r'Math\.Max\b',     'max',        code)
    code = re.sub(r'Math\.Min\b',     'min',        code)
    code = re.sub(r'Math\.Floor\b',   'math.floor', code)
    code = re.sub(r'Math\.Ceiling\b', 'math.ceil',  code)
    code = re.sub(r'Math\.Round\b',   'round',      code)
    code = re.sub(r'Math\.Sqrt\b',    'math.sqrt',  code)
    code = re.sub(r'Math\.Pow\b',     'math.pow',   code)

    # Constants
    code = code.replace("double.MaxValue", "float('inf')")
    code = code.replace("double.MinValue", "float('-inf')")
    code = code.replace("int.MaxValue",    "999999999")
    code = code.replace("true",  "True")
    code = code.replace("false", "False")
    code = code.replace("null",  "None")

    # Strip leading zeros from integer literals (093000 → 93000, illegal in Python 3)
    code = re.sub(r'\b0+([1-9]\d*)\b', r'\1', code)

    # Remove C# explicit type casts — (int), (double), (float), etc.
    code = re.sub(r'\(\s*(?:int|double|float|long|short|byte|char)\s*\)', '', code)

    # NT helpers — ToTime(Time[n]) MUST come before bare Time[n] translation
    code = re.sub(r'ToTime\s*\(\s*Time\s*\[(\d+)\]\s*\)', r'sim._to_time(\1)', code)
    code = re.sub(r'Bars\.IsFirstBarOfSession\b', 'sim._is_first_bar_of_session()', code)
    code = re.sub(r'\bCurrentBar\b',     'sim.i', code)
    code = re.sub(r'\bBarsInProgress\b', '0',     code)

    # NT instrument properties
    code = re.sub(r'\bTickSize\b',  "sim.spec.get('tick_size', 0.25)",  code)
    code = re.sub(r'\bTickValue\b', "sim.spec.get('tick_value', 12.50)", code)
    code = re.sub(r'\bPointValue\b',"sim.spec.get('point_value', 50.0)", code)

    # Week identifier: Time[n].Date.AddDays(...).GetHashCode()  (before bare Time[n])
    code = re.sub(
        r'Time\s*\[\d+\]\s*\.Date\s*\.AddDays\s*\([^)]*\)\s*\.GetHashCode\s*\(\)',
        'sim._week_id()',
        code
    )

    # Bare Time[n] → sim._time(n)  (after ToTime() and week-ID patterns)
    code = re.sub(r'\bTime\s*\[(\d+)\]', r'sim._time(\1)', code)

    # C# DateTime property → Python Timestamp attribute
    code = re.sub(r'\.DayOfWeek\b', '.dayofweek', code)
    code = re.sub(r'\.DayOfYear\b', '.dayofyear', code)
    code = re.sub(r'\.Hour\b',      '.hour',      code)
    code = re.sub(r'\.Minute\b',    '.minute',    code)
    code = re.sub(r'\.Second\b',    '.second',    code)

    # Position
    code = re.sub(r'Position\.MarketPosition\b', 'sim.position.market_position', code)
    code = re.sub(r'Position\.Quantity\b',        'sim.position.quantity',        code)
    code = re.sub(r'Position\.AveragePrice\b',    'sim.position.average_price',   code)
    code = re.sub(r'MarketPosition\.Long\b',   '"Long"',    code)
    code = re.sub(r'MarketPosition\.Short\b',  '"Short"',   code)
    code = re.sub(r'MarketPosition\.Flat\b',   '"Flat"',    code)
    code = re.sub(r'CalculationMode\.Price\b', '"Price"',   code)
    code = re.sub(r'CalculationMode\.Ticks\b', '"Ticks"',   code)
    code = re.sub(r'CalculationMode\.Percent\b','"Percent"', code)

    # ── Sub-band property expansion: bb.Lower → bb_lower, bb.Upper → bb_upper, bb.Middle → bb_middle
    # Must run before CrossAbove and indicator[n] translations.
    code = re.sub(r'\b(\w+)\.Upper\b',  r'\1_upper',  code)
    code = re.sub(r'\b(\w+)\.Lower\b',  r'\1_lower',  code)
    code = re.sub(r'\b(\w+)\.Middle\b', r'\1_middle', code)

    # Price bars
    code = re.sub(r'\bClose\s*\[(\d+)\]',  r'sim._close(\1)',  code)
    code = re.sub(r'\bOpen\s*\[(\d+)\]',   r'sim._open(\1)',   code)
    code = re.sub(r'\bHigh\s*\[(\d+)\]',   r'sim._high(\1)',   code)
    code = re.sub(r'\bLow\s*\[(\d+)\]',    r'sim._low(\1)',    code)
    code = re.sub(r'\bVolume\s*\[(\d+)\]', r'sim._volume(\1)', code)

    # Indicator access (named indicators from parse)
    for name in indicators:
        code = re.sub(rf'\b{re.escape(name)}\s*\[(\d+)\]',
                      rf'sim._ind("{name}", \1)', code)

    # Sub-band array access for expanded names (e.g. bb_lower[0] → sim._ind("bb_lower", 0))
    code = re.sub(
        r'\b(\w+_(?:lower|middle|upper))\s*\[(\d+)\]',
        r'sim._ind("\1", \2)', code
    )

    # CrossAbove / CrossBelow — args can be indicator names or bare price-series names
    code = re.sub(
        r'\bCrossAbove\s*\(\s*(\w+)\s*,\s*(\w+)\s*,\s*\d+\s*\)',
        r'sim._cross_above("\1", "\2")', code
    )
    code = re.sub(
        r'\bCrossBelow\s*\(\s*(\w+)\s*,\s*(\w+)\s*,\s*\d+\s*\)',
        r'sim._cross_below("\1", "\2")', code
    )

    # NT order methods
    code = re.sub(r'\bEnterLong\s*\(',        'sim.enter_long(',        code)
    code = re.sub(r'\bEnterShort\s*\(',       'sim.enter_short(',       code)
    code = re.sub(r'\bExitLong\s*\(',         'sim.exit_long(',         code)
    code = re.sub(r'\bExitShort\s*\(',        'sim.exit_short(',        code)
    code = re.sub(r'\bSetStopLoss\s*\(',      'sim.set_stop_loss(',     code)
    code = re.sub(r'\bSetProfitTarget\s*\(', 'sim.set_profit_target(', code)
    code = re.sub(r'\bPrint\s*\(',            'sim._print(',            code)

    # Member variable access → sim.X  (longest names first to avoid partial matches)
    all_vars = sorted(set(member_vars + props), key=len, reverse=True)
    for var in all_vars:
        code = re.sub(
            rf'(?<![.\w"])\b{re.escape(var)}\b(?!\s*[\(\"])',
            f'sim.{var}',
            code
        )

    # ++ / -- operators  (must come AFTER sim.X substitution so we catch sim.foo++)
    code = re.sub(r'([\w.]+)\s*\+\+', r'\1 += 1', code)
    code = re.sub(r'([\w.]+)\s*--',   r'\1 -= 1', code)
    code = re.sub(r'\+\+\s*([\w.]+)', r'\1 += 1', code)
    code = re.sub(r'--\s*([\w.]+)',   r'\1 -= 1', code)

    # Type declaration removal
    code = re.sub(
        r'\b(?:double|float|int|long|bool|string|var|object|DateTime)\s+(\w+)\s*=',
        r'\1 =', code
    )
    code = re.sub(
        r'\b(?:double|float|int|long|bool|string|var|object|DateTime)\s+\w+\s*;',
        '', code
    )

    # Trailing semicolons
    code = re.sub(r';(\s*)$', r'\1', code, flags=re.MULTILINE)

    # return;
    code = re.sub(r'\breturn\s*;', 'return', code)

    # C# ternary operator:  cond ? true_val : false_val  →  (true_val if cond else false_val)
    # Applied line-by-line; skips f-strings and comment lines to avoid `:` collisions.
    code = _translate_ternary(code)

    # Rename local variables that shadow Python builtins (min, max)
    # If the code assigns  min = ...  or  max = ...  as a plain variable,
    # rename all non-function-call usages so they don't break built-in calls.
    for _bn in ('min', 'max'):
        if re.search(rf'(?<![.\w]){_bn}\s*=[^=]', code):
            code = re.sub(
                rf'(?<![.\w])\b{_bn}\b(?!\s*\()',
                f'_{_bn}_',
                code
            )

    return code


# ── Block converter ────────────────────────────────────────────────────────────

def _convert_blocks(code: str) -> str:
    # Step 1: join multi-line conditions into a single line
    code = _join_multiline_conditions(code)

    lines = code.split('\n')
    result = []
    indent = 0
    # When True, the very next non-empty non-brace line gets one extra indent level
    pending_single = False

    for line in lines:
        stripped = line.strip()

        if not stripped:
            result.append('')
            continue

        # ── lone closing brace ──
        if stripped in ('}', '};', '},'):
            indent = max(0, indent - 1)
            pending_single = False
            continue

        # ── } else if (...) { ──
        m = re.match(r'^}\s*else\s+if\s*\((.*)\)\s*(\{?)\s*$', stripped)
        if m:
            indent = max(0, indent - 1)
            result.append(_ind(indent) + f'elif {m.group(1)}:')
            if m.group(2) == '{':
                indent += 1
            else:
                pending_single = True
            continue

        # ── } else { ──
        m = re.match(r'^}\s*else\s*(\{?)\s*$', stripped)
        if m:
            indent = max(0, indent - 1)
            result.append(_ind(indent) + 'else:')
            if m.group(1) == '{':
                indent += 1
            else:
                pending_single = True
            continue

        # ── lone opening brace ──
        if stripped == '{':
            # Opening brace after a pending_single cancels single-stmt mode
            if pending_single:
                pending_single = False
            indent += 1
            continue

        # ── if (cond) stmt  (inline single-line, no braces) ──
        # Use depth counting so nested function calls (e.g. sim._to_time(0)) don't confuse
        _prefix = re.match(r'^if\s*\(', stripped)
        if _prefix and not stripped.endswith('{'):
            _depth = 0
            _close = -1
            for _k in range(_prefix.end() - 1, len(stripped)):
                if stripped[_k] == '(':  _depth += 1
                elif stripped[_k] == ')':
                    _depth -= 1
                    if _depth == 0:
                        _close = _k
                        break
            if _close != -1:
                _rest = stripped[_close + 1:].strip()
                if _rest and not _rest.startswith('{'):
                    _cond = stripped[_prefix.end(): _close]
                    result.append(_ind(indent) + f'if {_cond}:')
                    result.append(_ind(indent + 1) + _rest)
                    continue

        # ── if (...) { or if (...) ──
        m = re.match(r'^if\s*\((.*)\)\s*(\{?)\s*$', stripped)
        if m:
            result.append(_ind(indent) + f'if {m.group(1)}:')
            if m.group(2) == '{':
                indent += 1
                pending_single = False
            else:
                pending_single = True
            continue

        # ── else { or else ──
        m = re.match(r'^else\s*(\{?)\s*$', stripped)
        if m:
            result.append(_ind(indent) + 'else:')
            if m.group(1) == '{':
                indent += 1
                pending_single = False
            else:
                pending_single = True
            continue

        # ── for (int i = a; i </<= b; i++) { ──
        m = re.match(
            r'^for\s*\(\s*(?:int|var|long)?\s*(\w+)\s*=\s*([^;]+);\s*\1\s*([<>]=?)\s*([^;]+);\s*\1(?:\+\+|--)\s*\)\s*(\{?)\s*$',
            stripped
        )
        if m:
            vn, start, op, end = m.group(1), m.group(2).strip(), m.group(3), m.group(4).strip()
            range_end = f'int({end}) + 1' if op == '<=' else \
                        f'int({end})'     if op == '<'  else \
                        f'int({end}) - 1' if op == '>=' else f'int({end})'
            result.append(_ind(indent) + f'for {vn} in range(int({start}), {range_end}):')
            if m.group(5) == '{':
                indent += 1
                pending_single = False
            else:
                pending_single = True
            continue

        # ── while (...) { ──
        m = re.match(r'^while\s*\((.*)\)\s*(\{?)\s*$', stripped)
        if m:
            result.append(_ind(indent) + f'while {m.group(1)}:')
            if m.group(2) == '{':
                indent += 1
                pending_single = False
            else:
                pending_single = True
            continue

        # ── line ending with { (catch-all) ──
        if stripped.endswith('{'):
            result.append(_ind(indent) + stripped[:-1].rstrip() + ':')
            indent += 1
            pending_single = False
            continue

        # ── regular statement ──
        # If a single-statement block is pending, this line is that statement
        if pending_single:
            result.append(_ind(indent + 1) + stripped)
            pending_single = False
        else:
            result.append(_ind(indent) + stripped)

    return '\n'.join(result)


def _join_multiline_conditions(code: str) -> str:
    """
    Join C# if/for/while conditions that span multiple lines:
        if (!x && y &&
            z > 0)
        {
    becomes a single line before block conversion.
    """
    lines = code.split('\n')
    result = []
    accumulating = False
    depth = 0
    parts = []

    for line in lines:
        stripped = line.strip()

        if not accumulating:
            # Does this line start an if/for/while with an unclosed paren?
            if re.match(r'^(?:if|for|while|else\s+if)\s*\(', stripped):
                opens  = stripped.count('(')
                closes = stripped.count(')')
                if opens > closes:
                    accumulating = True
                    depth = opens - closes
                    parts = [stripped]
                    continue
            result.append(line)
        else:
            depth += stripped.count('(') - stripped.count(')')
            parts.append(stripped)
            if depth <= 0:
                result.append(' '.join(parts))
                accumulating = False
                parts = []
                depth = 0

    if parts:
        result.append(' '.join(parts))
    return '\n'.join(result)


def _ind(level: int) -> str:
    return '    ' * level


# ── Ternary translation ────────────────────────────────────────────────────────

def _translate_ternary(code: str) -> str:
    """Translate C# ternary  cond ? a : b  →  (a if (cond) else b)  line-by-line.

    Handles simple assignment ternaries.  Skips lines with f-strings or comments.
    Does NOT handle nested ternaries (two `?` on one line → left unchanged).
    """
    return '\n'.join(_ternary_line(line) for line in code.split('\n'))


def _ternary_line(line: str) -> str:
    stripped = line.strip()
    # Skip blank lines, comment lines, f-string lines
    if not stripped or stripped.startswith('#') or 'f"' in line or "f'" in line:
        return line
    # Must contain a standalone `?`  (not part of !=, <=, >=, ??, ?=)
    if not re.search(r'(?<![!<>=?])\?(?![?=])', line):
        return line

    # Split on the ternary `?` — skip if we find 0 or >1 occurrences
    parts = re.split(r'(?<![!<>=?])\?(?![?=])', line)
    if len(parts) != 2:
        return line

    condition_side = parts[0]   # everything before `?`
    rhs            = parts[1]   # everything after `?`

    # Find the matching `:` in rhs at paren-depth 0
    depth     = 0
    colon_pos = -1
    for i, ch in enumerate(rhs):
        if   ch in '([{': depth += 1
        elif ch in ')]}': depth -= 1
        elif ch == ':' and depth == 0:
            colon_pos = i
            break
    if colon_pos < 0:
        return line

    true_val  = rhs[:colon_pos].strip()
    false_val = rhs[colon_pos + 1:].strip().rstrip(';').strip()

    # Split condition_side into assignment prefix + condition expression
    # e.g.  "    x = cond "  →  prefix="    x = ", cond="cond"
    assign_m = re.match(r'^(\s*(?:[\w.]+\s*[+\-*/%&|^]?=\s*)+)(.+)$',
                        condition_side)
    if assign_m:
        prefix = assign_m.group(1)
        cond   = assign_m.group(2).strip()
    else:
        prefix = ''
        cond   = condition_side.strip()

    return f'{prefix}({true_val} if ({cond}) else {false_val})'
