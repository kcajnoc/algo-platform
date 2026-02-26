"""
Translate MQL5 OnTick / OnBar body to Python for the sim engine.

Pipeline:
  1. _apply_substitutions()   — regex replacements (MQL5 API → sim.* calls)
  2. _c_to_py_blocks()        — convert C { } blocks to Python indentation
  3. wrap in  def _on_bar(sim, bars):
"""
import re


def translate_mql5(parsed: dict) -> str:
    """
    Returns the body of the _on_bar function as plain Python lines.
    The engine wraps these lines in:
        def _on_bar(sim, math, abs, max, min, round):
    so we must NOT include the def line or import statements here.
    """
    raw           = parsed.get('on_tick_raw', '') or ''
    buf_to_handle = parsed.get('buf_to_handle', {})   # {array: (handle, buf_idx)}
    input_names   = list(parsed.get('inputs', {}).keys())

    code = _apply_substitutions(raw, buf_to_handle, input_names)
    code = _c_to_py_blocks(code)

    # Return just the body lines (engine adds the def wrapper)
    lines = []
    for line in code.splitlines():
        if line.strip():
            lines.append(line)
        else:
            lines.append('')
    if not lines or not any(l.strip() for l in lines):
        lines = ['pass']
    return '\n'.join(lines)


# ── Arg-parsing helpers ────────────────────────────────────────────────────────

def _split_call_args(code: str, paren_start: int):
    """
    Given code[paren_start] == '(', parse comma-separated args while
    respecting nested parentheses. Returns (list_of_arg_strings, closing_paren_idx).
    """
    assert code[paren_start] == '('
    depth   = 0
    args    = []
    current = []
    i       = paren_start
    while i < len(code):
        c = code[i]
        if c == '(':
            depth += 1
            if depth > 1:
                current.append(c)
        elif c == ')':
            depth -= 1
            if depth == 0:
                args.append(''.join(current).strip())
                return args, i
            else:
                current.append(c)
        elif c == ',' and depth == 1:
            args.append(''.join(current).strip())
            current = []
        else:
            current.append(c)
        i += 1
    args.append(''.join(current).strip())
    return args, i - 1


def _replace_trade_calls(code: str) -> str:
    """
    Replace trade.Buy(vol,sym,price,sl,tp,...) and trade.Sell(...)
    with sim.enter_long/short() + conditional set_stop_loss/set_profit_target.
    """
    pat = re.compile(r'\btrade\s*\.\s*(Buy|Sell)\s*\(')
    out = []
    i   = 0
    while i < len(code):
        m = pat.search(code, i)
        if not m:
            out.append(code[i:])
            break
        out.append(code[i:m.start()])
        direction  = m.group(1)
        paren_pos  = code.index('(', m.start())
        args, end  = _split_call_args(code, paren_pos)
        vol    = args[0].strip() if len(args) > 0 else '1'
        sl     = args[3].strip() if len(args) > 3 else '0'
        tp     = args[4].strip() if len(args) > 4 else '0'
        signal = '"Long"' if direction == 'Buy' else '"Short"'
        enter  = 'enter_long' if direction == 'Buy' else 'enter_short'
        repl   = f'sim.{enter}(max(1, int({vol})))'
        # engine.set_stop_loss / set_profit_target ignore 0.0, so no guard needed
        if sl not in ('0', '0.0', ''):
            repl += f'\nsim.set_stop_loss({signal}, "Price", ({sl}))'
        if tp not in ('0', '0.0', ''):
            repl += f'\nsim.set_profit_target({signal}, "Price", ({tp}))'
        out.append(repl)
        i = end + 1
    return ''.join(out)


def _replace_position_modify(code: str) -> str:
    """Replace trade.PositionModify(sym, sl, tp) → sim.modify_position(sl, tp)."""
    pat = re.compile(r'\btrade\s*\.\s*PositionModify\s*\(')
    out = []
    i   = 0
    while i < len(code):
        m = pat.search(code, i)
        if not m:
            out.append(code[i:])
            break
        out.append(code[i:m.start()])
        paren_pos = code.index('(', m.start())
        args, end = _split_call_args(code, paren_pos)
        sl = args[1].strip() if len(args) > 1 else '0'
        tp = args[2].strip() if len(args) > 2 else '0'
        out.append(f'sim.modify_position(({sl}), ({tp}))')
        i = end + 1
    return ''.join(out)


# ── Substitutions ──────────────────────────────────────────────────────────────

def _apply_substitutions(code: str, buf_to_handle: dict, input_names: list) -> str:

    # ── CopyBuffer / ArraySetAsSeries — drop entirely (pre-computed) ──────────
    # Guard pattern: if (CopyBuffer(...) < 0) return;
    code = re.sub(
        r'if\s*\(\s*CopyBuffer\s*\([^)]*\)\s*[<>]=?\s*\d+\s*\)\s*\{?\s*return\s*;?\s*\}?',
        '', code
    )
    code = re.sub(r'\bCopyBuffer\s*\([^)]*\)\s*;?', '', code)
    code = re.sub(r'\bArraySetAsSeries\s*\([^)]*\)\s*;?', '', code)
    code = re.sub(r'\bArrayResize\s*\([^)]*\)\s*;?', '', code)
    code = re.sub(r'\bArrayFree\s*\([^)]*\)\s*;?', '', code)

    # ── Normalise semicolon-separated statements to separate lines ────────────
    # Must happen BEFORE type-declaration stripping so each declaration is at
    # the start of its own line and the ^-anchored regex can match it.
    new_lines = []
    for raw_line in code.splitlines():
        parts = [p.strip() for p in raw_line.split(';') if p.strip()]
        if len(parts) > 1:
            new_lines.extend(parts)
        else:
            new_lines.append(raw_line)
    code = '\n'.join(new_lines)

    # ── Type-qualified local var declarations → strip type prefix ─────────────
    # double x = expr  →  x = expr
    code = re.sub(
        r'^\s*(?:static\s+)?(double|float|int|long|bool|string|datetime)\s+(\w+)\s*=',
        r'\2 =',
        code, flags=re.MULTILINE
    )
    # double x  →  x = 0.0   (uninitialized declaration, no initializer)
    code = re.sub(r'^\s*(double|float)\s+(\w+)\s*$', r'\2 = 0.0', code, flags=re.MULTILINE)
    code = re.sub(r'^\s*(int|long)\s+(\w+)\s*$',     r'\2 = 0',   code, flags=re.MULTILINE)
    code = re.sub(r'^\s*(bool)\s+(\w+)\s*$',          r'\2 = False', code, flags=re.MULTILINE)

    # ── Buffer array accesses → sim._ind("handle", n) ─────────────────────────
    for arr_name, (handle_name, buf_idx) in buf_to_handle.items():
        # arr[literal]
        code = re.sub(
            rf'\b{re.escape(arr_name)}\[(\d+)\]',
            lambda m, h=handle_name: f'sim._ind("{h}", {m.group(1)})',
            code
        )
        # arr[variable]
        code = re.sub(
            rf'\b{re.escape(arr_name)}\[(\w+)\]',
            lambda m, h=handle_name: f'sim._ind("{h}", int({m.group(1)}))',
            code
        )

    # ── MQL5 price arrays: Close[n] etc. ─────────────────────────────────────
    for arr, fn in [('Close',  '_close'), ('Open',  '_open'),
                    ('High',   '_high'),  ('Low',   '_low'),
                    ('Volume', '_volume')]:
        code = re.sub(
            rf'\b{arr}\[(\d+)\]',
            lambda m, f=fn: f'sim.{f}({m.group(1)})',
            code
        )
        code = re.sub(
            rf'\b{arr}\[(\w+)\]',
            lambda m, f=fn: f'sim.{f}(int({m.group(1)}))',
            code
        )

    # ── Direct price functions: iClose(_Symbol, _Period, n) ──────────────────
    for fn_name, sim_fn in [('iClose', '_close'), ('iOpen',  '_open'),
                             ('iHigh',  '_high'),  ('iLow',   '_low')]:
        # 3-arg form with literal offset
        code = re.sub(
            rf'\b{fn_name}\s*\([^,)]+,[^,)]+,\s*(\d+)\s*\)',
            lambda m, f=sim_fn: f'sim.{f}({m.group(1)})',
            code
        )

    # ── Position management ───────────────────────────────────────────────────
    code = re.sub(r'\bPositionSelect\s*\([^)]*\)',  'sim.has_position()', code)
    code = re.sub(r'\bPositionExists\s*\([^)]*\)',  'sim.has_position()', code)
    code = re.sub(
        r'\bPositionGetInteger\s*\(\s*POSITION_TYPE\s*\)\s*==\s*POSITION_TYPE_BUY',
        'sim.is_long()', code
    )
    code = re.sub(
        r'\bPositionGetInteger\s*\(\s*POSITION_TYPE\s*\)\s*==\s*POSITION_TYPE_SELL',
        'sim.is_short()', code
    )
    code = re.sub(r'\bPositionGetDouble\s*\(\s*POSITION_PROFIT\s*\)', 'sim.position_profit()', code)
    code = re.sub(r'\bPositionGetDouble\s*\([^)]*\)', '0.0', code)
    code = re.sub(r'\bPositionGetInteger\s*\([^)]*\)', '0', code)
    code = re.sub(r'\bPositionGetString\s*\([^)]*\)', '""', code)

    # ── Trade entry / modification ────────────────────────────────────────────
    # trade.Buy/Sell(volume, symbol, price, sl, tp, comment)
    code = _replace_trade_calls(code)

    # Simple pending-order types (no SL/TP extraction needed)
    code = re.sub(r'\btrade\s*\.\s*BuyStop\s*\([^)]*\)',   'sim.enter_long(1)',  code)
    code = re.sub(r'\btrade\s*\.\s*SellStop\s*\([^)]*\)',  'sim.enter_short(1)', code)
    code = re.sub(r'\btrade\s*\.\s*BuyLimit\s*\([^)]*\)',  'sim.enter_long(1)',  code)
    code = re.sub(r'\btrade\s*\.\s*SellLimit\s*\([^)]*\)', 'sim.enter_short(1)', code)

    # trade.PositionModify(_Symbol, new_sl, new_tp) → modify_position
    code = _replace_position_modify(code)

    # ── Trade exit ────────────────────────────────────────────────────────────
    code = re.sub(
        r'\btrade\s*\.\s*PositionClose\s*\([^)]*\)',
        '(sim.exit_long() if sim._open_longs else sim.exit_short())',
        code
    )
    # Fallback: OrderSend → skip
    code = re.sub(r'\bOrderSend\s*\([^)]*\)', 'pass  # OrderSend not supported', code)

    # ── Math functions ────────────────────────────────────────────────────────
    for mql_fn, py_fn in [
        ('NormalizeDouble', 'round'),
        ('MathAbs',   'abs'),     ('MathMax',   'max'),
        ('MathMin',   'min'),     ('MathRound', 'round'),
        ('MathFloor', 'math.floor'), ('MathCeil',  'math.ceil'),
        ('MathSqrt',  'math.sqrt'),  ('MathLog',   'math.log'),
        ('MathLog10', 'math.log10'), ('MathPow',   'math.pow'),
        ('MathExp',   'math.exp'),
    ]:
        code = re.sub(rf'\b{mql_fn}\b', py_fn, code)

    # ── MQL5 constants ────────────────────────────────────────────────────────
    for k, v in [
        ('true', 'True'), ('false', 'False'),
        ('null', 'None'), ('NULL', 'None'),
        ('EMPTY_VALUE', '0.0'),
        ('DBL_MAX', "float('inf')"), ('DBL_MIN', "float('-inf')"),
        ('INVALID_HANDLE', '-1'),
        ('INIT_SUCCEEDED', '0'), ('INIT_FAILED', '1'),
    ]:
        code = re.sub(rf'\b{re.escape(k)}\b', v, code)

    # ── Symbol / period references ────────────────────────────────────────────
    code = re.sub(r'\b_Symbol\b',  '"SIM"', code)
    code = re.sub(r'\b_Period\b',  'None',  code)
    code = re.sub(r'\bSymbol\(\)', '"SIM"', code)
    code = re.sub(r'\bPeriod\(\)', 'None',  code)

    # ── Input parameters → sim.X ──────────────────────────────────────────────
    # Must run after buffer replacements so we don't accidentally rename handles
    for name in sorted(input_names, key=len, reverse=True):  # longest first
        code = re.sub(
            rf'(?<![.\w])\b{re.escape(name)}\b(?!\s*[\[(])',
            f'sim.{name}',
            code
        )

    # ── Logical operators ─────────────────────────────────────────────────────
    code = re.sub(r'&&', ' and ', code)
    code = re.sub(r'\|\|', ' or ', code)
    # ! not followed by = (logical NOT), not preceded by ! or =
    code = re.sub(r'(?<![=!<>!])!\s*(?!=)', 'not ', code)

    # ── C++ type casts → strip: (int)x → x ───────────────────────────────────
    code = re.sub(r'\(\s*(int|double|float|long|bool)\s*\)', '', code)

    # ── Print / Comment / Alert → remove ─────────────────────────────────────
    code = re.sub(r'\bPrint\s*\([^)]*\)\s*;?',   '', code)
    code = re.sub(r'\bComment\s*\([^)]*\)\s*;?', '', code)
    code = re.sub(r'\bAlert\s*\([^)]*\)\s*;?',   '', code)

    # ── return; → return ─────────────────────────────────────────────────────
    code = re.sub(r'\breturn\s*(INIT_SUCCEEDED|INIT_FAILED|0|1)\s*;', '', code)
    code = re.sub(r'\breturn\s*;', 'return', code)

    # ── Remove trailing semicolons ────────────────────────────────────────────
    code = re.sub(r';', '', code)

    return code


# ── C { } → Python indentation ────────────────────────────────────────────────

def _c_to_py_blocks(code: str) -> str:
    """Convert C-style { } blocks to Python indentation."""
    lines = code.splitlines()
    out   = []
    depth = 0
    i = 0

    while i < len(lines):
        raw      = lines[i]
        stripped = raw.strip()
        i += 1

        if not stripped:
            out.append('')
            continue

        # ── Closing brace ─────────────────────────────────────────────────────
        if stripped == '}':
            depth = max(0, depth - 1)
            continue

        # ── } else { ─────────────────────────────────────────────────────────
        if re.match(r'^\}\s*else\s*\{$', stripped):
            depth = max(0, depth - 1)
            out.append('    ' * depth + 'else:')
            depth += 1
            continue

        # ── } else if (...) { ────────────────────────────────────────────────
        m = re.match(r'^\}\s*else\s+if\s*\((.+)\)\s*\{$', stripped)
        if m:
            depth = max(0, depth - 1)
            out.append('    ' * depth + f'elif {m.group(1)}:')
            depth += 1
            continue

        # ── else { ───────────────────────────────────────────────────────────
        if re.match(r'^else\s*\{$', stripped):
            out.append('    ' * depth + 'else:')
            depth += 1
            continue

        # ── Opening brace alone ───────────────────────────────────────────────
        if stripped == '{':
            depth += 1
            continue

        # ── Line ending with { (control statement) ────────────────────────────
        if stripped.endswith('{'):
            stmt = _transform_ctrl(stripped[:-1].rstrip())
            out.append('    ' * depth + stmt + ':')
            depth += 1
            continue

        # ── Inline { body } on one line ───────────────────────────────────────
        if '{' in stripped and '}' in stripped:
            oi = stripped.index('{')
            ci = stripped.rindex('}')
            head = _transform_ctrl(stripped[:oi].rstrip())
            body = stripped[oi + 1: ci].strip()
            out.append('    ' * depth + head + ':')
            if body:
                out.append('    ' * (depth + 1) + body)
            continue

        # ── Brace-less control ────────────────────────────────────────────────
        if re.match(r'^(if|else\s*if|while|for)\s*\(', stripped):
            ctrl_str, body_str = _split_ctrl_body(stripped)
            stmt = _transform_ctrl(ctrl_str)
            if body_str and not body_str.startswith('{'):
                # Inline: if(cond) stmt — both on same line
                out.append('    ' * depth + stmt + ':')
                out.append('    ' * (depth + 1) + body_str)
            else:
                # Header only: body on next line or in {
                out.append('    ' * depth + stmt + ':')
                while i < len(lines) and not lines[i].strip():
                    i += 1
                if i < len(lines):
                    body_line = lines[i].strip()
                    if body_line and body_line != '{':
                        out.append('    ' * (depth + 1) + body_line)
                        i += 1
                    elif body_line == '{':
                        depth += 1
                        i += 1
            continue

        # ── else without braces ───────────────────────────────────────────────
        if stripped == 'else':
            out.append('    ' * depth + 'else:')
            while i < len(lines) and not lines[i].strip():
                i += 1
            if i < len(lines):
                body_line = lines[i].strip()
                if body_line and body_line != '{':
                    out.append('    ' * (depth + 1) + body_line)
                    i += 1
            continue

        # ── Regular statement ─────────────────────────────────────────────────
        out.append('    ' * depth + stripped)

    return '\n'.join(out)


def _split_ctrl_body(s: str):
    """
    For  if(cond) body  or  if(cond) (nothing),
    returns (ctrl_part, body_part_or_None).
    Uses paren-depth tracking to find the end of the condition.
    """
    m = re.match(r'^(if|while|else\s+if|for)\s*\(', s)
    if not m:
        return s, None
    paren_start = s.index('(', m.start())
    depth = 0
    for idx in range(paren_start, len(s)):
        if s[idx] == '(':
            depth += 1
        elif s[idx] == ')':
            depth -= 1
            if depth == 0:
                ctrl = s[:idx + 1]
                body = s[idx + 1:].strip()
                return ctrl, body if body else None
    return s, None


def _transform_ctrl(s: str) -> str:
    """Transform a control-flow header string to Python syntax."""
    s = s.strip()

    # else if (cond)
    m = re.match(r'^else\s+if\s*\((.+)\)$', s)
    if m:
        return f'elif {m.group(1)}'

    # if (cond) / while (cond)
    m = re.match(r'^(if|while)\s*\((.+)\)$', s)
    if m:
        return f'{m.group(1)} {m.group(2)}'

    # for (type? var = init; var OP end; var++) → for var in range(...)
    m = re.match(
        r'^for\s*\(\s*(?:\w+\s+)?(\w+)\s*=\s*([^;]+);\s*\w+\s*(<|<=)\s*([^;]+);\s*\w+\+\+\s*\)$',
        s
    )
    if m:
        var, start, op, end = m.group(1), m.group(2).strip(), m.group(3), m.group(4).strip()
        end_expr = f'int({end}) + 1' if op == '<=' else f'int({end})'
        return f'for {var} in range(int({start}), {end_expr})'

    return s
