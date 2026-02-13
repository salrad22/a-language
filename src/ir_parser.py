import re


def parse_program(source):
    """Parse IR source into a list of blocks (multi-block support)."""
    lines = source.strip().split('\n')
    block_chunks = []
    current_chunk = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith('BLOCK ') and current_chunk:
            block_chunks.append('\n'.join(current_chunk))
            current_chunk = []
        current_chunk.append(line)

    if current_chunk:
        block_chunks.append('\n'.join(current_chunk))

    blocks = {}
    block_order = []
    for chunk in block_chunks:
        block = parse(chunk)
        blocks[block['name']] = block
        block_order.append(block['name'])

    return blocks, block_order


def parse(source):
    """Parse IR source text into a structured block dictionary."""
    lines = source.strip().split('\n')
    block = {
        'name': None,
        'intent': None,
        'inputs': [],
        'output': {},
        'steps': [],
        'proof': []
    }

    current_section = None
    raw_steps = []

    for line in lines:
        stripped = line.strip()

        # Skip empty lines and comments
        if not stripped or stripped.startswith('#'):
            continue

        # Block header
        if stripped.startswith('BLOCK '):
            block['name'] = stripped[6:].strip()
            current_section = None
            continue

        # Intent
        if stripped.startswith('INTENT:'):
            block['intent'] = stripped[7:].strip().strip('"')
            current_section = None
            continue

        # Section: INPUTS
        if stripped.startswith('INPUTS:'):
            rest = stripped[7:].strip()
            if rest.lower() == 'none':
                block['inputs'] = []
                current_section = None
            else:
                current_section = 'inputs'
            continue

        # Section: OUTPUT
        if stripped.startswith('OUTPUT:'):
            current_section = 'output'
            continue

        # Section: STEPS
        if stripped.startswith('STEPS:'):
            current_section = 'steps'
            continue

        # Section: PROOF
        if stripped.startswith('PROOF:'):
            current_section = 'proof'
            continue

        # Parse content based on current section
        if current_section == 'inputs':
            match = re.match(r'(\w+):\s*(.+)', stripped)
            if match:
                name = match.group(1)
                type_info = match.group(2).strip()
                block['inputs'].append({'name': name, 'type': type_info})

        elif current_section == 'output':
            match = re.match(r'(\w+):\s*(\w+)', stripped)
            if match:
                block['output'][match.group(1)] = match.group(2)

        elif current_section == 'steps':
            match = re.match(r'\d+\.\s+(.*)', stripped)
            if match:
                # Numbered step
                raw_steps.append(match.group(1).strip())
            elif stripped.startswith('ON_FAIL'):
                # ON_FAIL line attaches to previous step
                raw_steps.append('__ONFAIL__' + stripped)

        elif current_section == 'proof':
            if stripped.startswith('-'):
                condition = stripped[1:].strip()
                block['proof'].append(condition)

    # Parse steps with nesting support
    block['steps'] = parse_steps(raw_steps)

    validate_block(block)
    return block


def parse_steps(raw_lines):
    """Parse a list of raw step lines, handling nested IF/WHILE blocks."""
    steps = []
    i = 0

    while i < len(raw_lines):
        line = raw_lines[i]

        # Skip ON_FAIL markers without a preceding step
        if line.startswith('__ONFAIL__'):
            raise SyntaxError("ON_FAIL without a preceding step")

        # IF ... THEN
        match = re.match(r'^IF\s+(.+)\s+THEN$', line)
        if match:
            condition = parse_expression(match.group(1).strip())
            then_lines = []
            else_lines = []
            current_branch = then_lines
            depth = 1
            i += 1

            while i < len(raw_lines) and depth > 0:
                check = raw_lines[i]

                if re.match(r'^IF\s+.+\s+THEN$', check):
                    depth += 1
                    current_branch.append(check)
                elif check == 'ENDIF' and depth == 1:
                    depth = 0
                elif check == 'ELSE' and depth == 1:
                    current_branch = else_lines
                elif check == 'ENDIF':
                    depth -= 1
                    current_branch.append(check)
                else:
                    current_branch.append(check)

                i += 1

            if depth != 0:
                raise SyntaxError("IF without matching ENDIF")

            steps.append({
                'action': 'IF',
                'condition': condition,
                'then_steps': parse_steps(then_lines),
                'else_steps': parse_steps(else_lines)
            })
            continue

        # WHILE ... DO
        match = re.match(r'^WHILE\s+(.+)\s+DO$', line)
        if match:
            condition = parse_expression(match.group(1).strip())
            body_lines = []
            depth = 1
            i += 1

            while i < len(raw_lines) and depth > 0:
                check = raw_lines[i]

                if re.match(r'^WHILE\s+.+\s+DO$', check):
                    depth += 1
                    body_lines.append(check)
                elif check == 'ENDWHILE' and depth == 1:
                    depth = 0
                elif check == 'ENDWHILE':
                    depth -= 1
                    body_lines.append(check)
                else:
                    body_lines.append(check)

                i += 1

            if depth != 0:
                raise SyntaxError("WHILE without matching ENDWHILE")

            steps.append({
                'action': 'WHILE',
                'condition': condition,
                'body_steps': parse_steps(body_lines)
            })
            continue

        # Structural markers outside control blocks
        if line in ('ELSE', 'ENDIF', 'ENDWHILE'):
            raise SyntaxError(f"Unexpected '{line}' outside of control block")

        # Regular step
        step = parse_step(line)
        i += 1

        # Check if next line is an ON_FAIL attachment
        if i < len(raw_lines) and raw_lines[i].startswith('__ONFAIL__'):
            on_fail_text = raw_lines[i][len('__ONFAIL__'):]
            step['on_fail'] = parse_on_fail(on_fail_text)
            i += 1

        steps.append(step)

    return steps


def parse_step(text):
    """Parse a single step into an action dictionary."""

    # SET variable = CALL block_name WITH arg=val, arg=val
    match = re.match(r'SET\s+(\w+)\s*=\s*CALL\s+(\w+)\s+WITH\s+(.*)', text)
    if match:
        target = match.group(1)
        block_name = match.group(2)
        args = parse_call_args(match.group(3).strip())
        return {'action': 'SET_CALL', 'target': target, 'block': block_name, 'args': args}

    # SET variable = CALL block_name (no args)
    match = re.match(r'SET\s+(\w+)\s*=\s*CALL\s+(\w+)$', text)
    if match:
        target = match.group(1)
        block_name = match.group(2)
        return {'action': 'SET_CALL', 'target': target, 'block': block_name, 'args': {}}

    # SET variable = expression
    match = re.match(r'SET\s+(\w+)\s*=\s*(.*)', text)
    if match:
        target = match.group(1)
        expr_text = match.group(2).strip()
        expression = parse_expression(expr_text)
        return {'action': 'SET', 'target': target, 'expression': expression}

    # VALIDATE condition
    match = re.match(r'VALIDATE\s+(.*)', text)
    if match:
        condition = parse_expression(match.group(1).strip())
        return {'action': 'VALIDATE', 'condition': condition}

    # CALL block_name WITH arg=val
    match = re.match(r'CALL\s+(\w+)\s+WITH\s+(.*)', text)
    if match:
        block_name = match.group(1)
        args = parse_call_args(match.group(2).strip())
        return {'action': 'CALL', 'block': block_name, 'args': args}

    # CALL block_name
    match = re.match(r'CALL\s+(\w+)$', text)
    if match:
        return {'action': 'CALL', 'block': match.group(1), 'args': {}}

    # APPEND list_var value
    match = re.match(r'APPEND\s+(\w+)\s+(.*)', text)
    if match:
        target = match.group(1)
        expr_text = match.group(2).strip()
        expression = parse_expression(expr_text)
        return {'action': 'APPEND', 'target': target, 'expression': expression}

    # PRINT variable
    match = re.match(r'PRINT\s+(\w+)', text)
    if match:
        return {'action': 'PRINT', 'target': match.group(1)}

    # RETURN variable
    match = re.match(r'RETURN\s+(\w+)', text)
    if match:
        return {'action': 'RETURN', 'target': match.group(1)}

    raise SyntaxError(f"Unknown step: {text}")


def parse_on_fail(text):
    """Parse an ON_FAIL directive into a strategy dictionary."""
    # Strip prefix
    if text.startswith('ON_FAIL:'):
        text = text[8:].strip()
    elif text.startswith('ON_FAIL ->'):
        text = text[10:].strip()
    elif text.startswith('ON_FAIL'):
        text = text[7:].strip()

    # ABORT "message"
    match = re.match(r'^ABORT\s+"(.*)"$', text)
    if match:
        return {'strategy': 'ABORT', 'message': match.group(1)}

    # ABORT (no message)
    if text == 'ABORT':
        return {'strategy': 'ABORT', 'message': 'Operation failed'}

    # DEFAULT expression
    match = re.match(r'^DEFAULT\s+(.*)', text)
    if match:
        expression = parse_expression(match.group(1).strip())
        return {'strategy': 'DEFAULT', 'expression': expression}

    raise SyntaxError(f"Unknown ON_FAIL strategy: {text}")


def parse_call_args(text):
    """Parse CALL arguments: key=value, key=value, ..."""
    args = {}
    for pair in split_list_items(text):
        match = re.match(r'(\w+)\s*=\s*(.*)', pair.strip())
        if match:
            name = match.group(1)
            value_expr = parse_expression(match.group(2).strip())
            args[name] = value_expr
        else:
            raise SyntaxError(f"Invalid CALL argument: {pair}")
    return args


def parse_expression(text):
    """Parse an expression into a structured dictionary."""

    # String literal: "..."
    match = re.match(r'^"(.*)"$', text)
    if match:
        return {'type': 'literal', 'value_type': 'text', 'value': match.group(1)}

    # List literal: [item, item, ...]
    match = re.match(r'^\[(.*)?\]$', text)
    if match:
        inner = match.group(1)
        if inner is None or inner.strip() == '':
            return {'type': 'literal', 'value_type': 'list', 'value': []}
        items = []
        for item_text in split_list_items(inner):
            items.append(parse_expression(item_text.strip()))
        return {'type': 'list_literal', 'items': items}

    # LENGTH variable
    match = re.match(r'^LENGTH\s+(\w+)$', text)
    if match:
        return {'type': 'length', 'target': match.group(1)}

    # Index access: variable[index]
    match = re.match(r'^(\w+)\[(.+)\]$', text)
    if match:
        var_name = match.group(1)
        index_expr = parse_expression(match.group(2).strip())
        return {'type': 'index', 'target': var_name, 'index': index_expr}

    # Logical: left AND/OR right
    for op in ['AND', 'OR']:
        parts = text.split(f' {op} ', 1)
        if len(parts) == 2:
            left = parse_expression(parts[0].strip())
            right = parse_expression(parts[1].strip())
            return {'type': 'logical', 'operator': op, 'left': left, 'right': right}

    # Logical: NOT expr
    if text.startswith('NOT '):
        operand = parse_expression(text[4:].strip())
        return {'type': 'logical', 'operator': 'NOT', 'operand': operand}

    # Comparison operators (check two-char before single-char)
    for op in ['>=', '<=', '!=', '==']:
        pattern = rf'^(.+?)\s*{re.escape(op)}\s*(.+)$'
        match = re.match(pattern, text)
        if match:
            left = parse_atom(match.group(1).strip())
            right = parse_atom(match.group(2).strip())
            return {'type': 'comparison', 'operator': op, 'left': left, 'right': right}

    for op in ['>', '<']:
        pattern = rf'^(.+?)\s*{re.escape(op)}\s*(.+)$'
        match = re.match(pattern, text)
        if match:
            left = parse_atom(match.group(1).strip())
            right = parse_atom(match.group(2).strip())
            return {'type': 'comparison', 'operator': op, 'left': left, 'right': right}

    # Arithmetic binary: left op right
    match = re.match(r'^(.+?)\s*([+\-*/])\s*(.+)$', text)
    if match:
        left = parse_atom(match.group(1).strip())
        operator = match.group(2)
        right = parse_atom(match.group(3).strip())
        return {
            'type': 'binary',
            'operator': operator,
            'left': left,
            'right': right
        }

    # Single atom
    return parse_atom(text)


def split_list_items(text):
    """Split comma-separated list items, respecting nested brackets and quotes."""
    items = []
    depth = 0
    current = []
    in_string = False

    for char in text:
        if char == '"':
            in_string = not in_string
            current.append(char)
        elif in_string:
            current.append(char)
        elif char == '[':
            depth += 1
            current.append(char)
        elif char == ']':
            depth -= 1
            current.append(char)
        elif char == ',' and depth == 0:
            items.append(''.join(current).strip())
            current = []
        else:
            current.append(char)

    if current:
        items.append(''.join(current).strip())

    return items


def parse_atom(text):
    """Parse a single value: string, boolean, number, or variable reference."""

    # String literal (needed for comparisons like name != "")
    match = re.match(r'^"(.*)"$', text)
    if match:
        return {'type': 'literal', 'value_type': 'text', 'value': match.group(1)}

    # Boolean literals
    if text == 'true':
        return {'type': 'literal', 'value_type': 'boolean', 'value': True}
    if text == 'false':
        return {'type': 'literal', 'value_type': 'boolean', 'value': False}

    # Number literal
    try:
        if '.' in text:
            return {'type': 'literal', 'value_type': 'number', 'value': float(text)}
        else:
            return {'type': 'literal', 'value_type': 'number', 'value': int(text)}
    except ValueError:
        pass

    # Variable reference
    if re.match(r'^\w+$', text):
        return {'type': 'variable', 'name': text}

    raise SyntaxError(f"Cannot parse expression: {text}")


def validate_block(block):
    """Check that a parsed block has required structure."""
    if not block['name']:
        raise SyntaxError("Block must have a name")
    if not block['intent']:
        raise SyntaxError("Block must have an INTENT")
    if not block['steps']:
        raise SyntaxError("Block must have at least one STEP")
