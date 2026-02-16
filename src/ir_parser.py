import re
import os


def parse_program(source, base_path=None):
    """Parse IR source into a list of blocks (multi-block support with imports)."""
    lines = source.strip().split('\n')
    imports = []
    block_lines = []

    # Separate IMPORT directives from block content
    for line in lines:
        stripped = line.strip()
        match = re.match(r'^IMPORT\s+"(.+)"$', stripped)
        if match:
            imports.append(match.group(1))
        else:
            block_lines.append(line)

    # Parse imported files first
    blocks = {}
    block_order = []
    imported_set = set()

    for import_path in imports:
        if base_path:
            full_path = os.path.join(base_path, import_path)
        else:
            full_path = import_path
        if full_path in imported_set:
            continue
        imported_set.add(full_path)
        try:
            with open(full_path, 'r') as f:
                import_source = f.read()
            import_dir = os.path.dirname(full_path)
            imp_blocks, imp_order = parse_program(import_source, base_path=import_dir)
            blocks.update(imp_blocks)
            block_order.extend(imp_order)
        except FileNotFoundError:
            raise SyntaxError(f"IMPORT: File '{full_path}' not found")

    # Parse blocks from this file
    block_chunks = []
    current_chunk = []
    remaining = '\n'.join(block_lines)

    for line in remaining.split('\n'):
        stripped = line.strip()
        if stripped.startswith('BLOCK ') and current_chunk:
            block_chunks.append('\n'.join(current_chunk))
            current_chunk = []
        current_chunk.append(line)

    if current_chunk:
        block_chunks.append('\n'.join(current_chunk))

    for chunk in block_chunks:
        chunk_stripped = chunk.strip()
        if not chunk_stripped:
            continue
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

    # SET list[index].key = expression (chained index + dot assignment)
    match = re.match(r'SET\s+(\w+)\[(.+)\]\.(\w+)\s*=\s*(.*)', text)
    if match:
        target = match.group(1)
        index_text = match.group(2).strip()
        key = match.group(3)
        expr_text = match.group(4).strip()
        index_expr = parse_expression(index_text)
        expression = parse_expression(expr_text)
        return {'action': 'SET_INDEX_KEY', 'target': target, 'index': index_expr, 'key': key, 'expression': expression}

    # SET list[index] = expression (index assignment)
    match = re.match(r'SET\s+(\w+)\[(.+)\]\s*=\s*(.*)', text)
    if match:
        target = match.group(1)
        index_text = match.group(2).strip()
        expr_text = match.group(3).strip()
        index_expr = parse_expression(index_text)
        expression = parse_expression(expr_text)
        return {'action': 'SET_INDEX', 'target': target, 'index': index_expr, 'expression': expression}

    # SET map.key = expression (dot assignment)
    match = re.match(r'SET\s+(\w+)\.(\w+)\s*=\s*(.*)', text)
    if match:
        target = match.group(1)
        key = match.group(2)
        expr_text = match.group(3).strip()
        expression = parse_expression(expr_text)
        return {'action': 'SET_KEY', 'target': target, 'key': key, 'expression': expression}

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

    # REMOVE list_var expression
    match = re.match(r'REMOVE\s+(\w+)\s+(.*)', text)
    if match:
        target = match.group(1)
        expr_text = match.group(2).strip()
        expression = parse_expression(expr_text)
        return {'action': 'REMOVE', 'target': target, 'expression': expression}

    # PRINT variable
    match = re.match(r'PRINT\s+(\w+)', text)
    if match:
        return {'action': 'PRINT', 'target': match.group(1)}

    # RETURN variable
    match = re.match(r'RETURN\s+(\w+)', text)
    if match:
        return {'action': 'RETURN', 'target': match.group(1)}

    # PERSIST variable TO "store_name"
    match = re.match(r'^PERSIST\s+(\w+)\s+TO\s+"(\w+)"$', text)
    if match:
        return {'action': 'PERSIST', 'source': match.group(1), 'store': match.group(2)}

    # LOAD variable FROM "store_name"
    match = re.match(r'^LOAD\s+(\w+)\s+FROM\s+"(\w+)"$', text)
    if match:
        return {'action': 'LOAD', 'target': match.group(1), 'store': match.group(2)}

    # EMIT "event_name" variable
    match = re.match(r'^EMIT\s+"(\w+)"\s+(\w+)$', text)
    if match:
        return {'action': 'EMIT', 'event': match.group(1), 'data': match.group(2)}
    # EMIT "event_name" (no data)
    match = re.match(r'^EMIT\s+"(\w+)"$', text)
    if match:
        return {'action': 'EMIT', 'event': match.group(1), 'data': None}

    # READ_FILE variable "path" (or READ_FILE variable path_var)
    match = re.match(r'^READ_FILE\s+(\w+)\s+"(.*)"$', text)
    if match:
        return {'action': 'READ_FILE', 'target': match.group(1),
                'path': {'type': 'literal', 'value_type': 'text', 'value': match.group(2)}}
    match = re.match(r'^READ_FILE\s+(\w+)\s+(\w+)$', text)
    if match:
        return {'action': 'READ_FILE', 'target': match.group(1),
                'path': {'type': 'variable', 'name': match.group(2)}}

    # WRITE_FILE "path" variable (or WRITE_FILE path_var variable)
    match = re.match(r'^WRITE_FILE\s+"(.*)"\s+(\w+)$', text)
    if match:
        return {'action': 'WRITE_FILE',
                'path': {'type': 'literal', 'value_type': 'text', 'value': match.group(1)},
                'source': match.group(2)}
    match = re.match(r'^WRITE_FILE\s+(\w+)\s+(\w+)$', text)
    if match:
        return {'action': 'WRITE_FILE',
                'path': {'type': 'variable', 'name': match.group(1)},
                'source': match.group(2)}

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

    # Map literal: {key: value, key: value}
    match = re.match(r'^\{(.*)\}$', text)
    if match:
        inner = match.group(1).strip()
        if not inner:
            return {'type': 'map_literal', 'pairs': []}
        pairs = []
        for pair_text in split_map_items(inner):
            pair_match = re.match(r'^(\w+)\s*:\s*(.+)$', pair_text.strip())
            if pair_match:
                pairs.append({
                    'key': pair_match.group(1),
                    'value': parse_expression(pair_match.group(2).strip())
                })
            else:
                raise SyntaxError(f"Invalid map entry: {pair_text}")
        return {'type': 'map_literal', 'pairs': pairs}

    # KEYS variable (get list of map keys)
    match = re.match(r'^KEYS\s+(\w+)$', text)
    if match:
        return {'type': 'keys', 'target': match.group(1)}

    # HAS_KEY variable key_name
    match = re.match(r'^HAS_KEY\s+(\w+)\s+"(\w+)"$', text)
    if match:
        return {'type': 'has_key', 'target': match.group(1), 'key': match.group(2)}

    # String operations (single-arg: variable)
    # UPPER variable, LOWER variable, TRIM variable
    for op in ['UPPER', 'LOWER', 'TRIM']:
        match = re.match(rf'^{op}\s+(\w+)$', text)
        if match:
            return {'type': 'string_op', 'op': op, 'target': match.group(1)}

    # CONCAT expr expr (two expressions -- careful with string literals)
    match = re.match(r'^CONCAT\s+(.*)', text)
    if match:
        rest = match.group(1).strip()
        left_text, right_text = split_concat_args(rest)
        left = parse_expression(left_text)
        right = parse_expression(right_text)
        return {'type': 'string_op', 'op': 'CONCAT', 'left': left, 'right': right}

    # CONTAINS variable "substring"
    match = re.match(r'^CONTAINS\s+(\w+)\s+"(.*)"$', text)
    if match:
        return {'type': 'string_op', 'op': 'CONTAINS', 'target': match.group(1),
                'substring': match.group(2)}

    # REPLACE variable "old" "new"
    match = re.match(r'^REPLACE\s+(\w+)\s+"(.*)"\s+"(.*)"$', text)
    if match:
        return {'type': 'string_op', 'op': 'REPLACE', 'target': match.group(1),
                'old': match.group(2), 'new': match.group(3)}

    # SPLIT variable "delimiter"
    match = re.match(r'^SPLIT\s+(\w+)\s+"(.*)"$', text)
    if match:
        return {'type': 'string_op', 'op': 'SPLIT', 'target': match.group(1),
                'delimiter': match.group(2)}

    # JOIN variable "delimiter"
    match = re.match(r'^JOIN\s+(\w+)\s+"(.*)"$', text)
    if match:
        return {'type': 'string_op', 'op': 'JOIN', 'target': match.group(1),
                'delimiter': match.group(2)}

    # SUBSTRING variable start end
    match = re.match(r'^SUBSTRING\s+(\w+)\s+(\d+)\s+(\d+)$', text)
    if match:
        return {'type': 'string_op', 'op': 'SUBSTRING', 'target': match.group(1),
                'start': int(match.group(2)), 'end': int(match.group(3))}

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

    # Type check: variable IS NOT type
    match = re.match(r'^(\w+)\s+IS\s+NOT\s+(\w+)$', text)
    if match:
        return {'type': 'type_check', 'target': match.group(1),
                'type_name': match.group(2), 'negated': True}

    # Type check: variable IS type
    match = re.match(r'^(\w+)\s+IS\s+(\w+)$', text)
    if match:
        return {'type': 'type_check', 'target': match.group(1),
                'type_name': match.group(2), 'negated': False}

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


def split_concat_args(text):
    """Split CONCAT arguments, respecting quoted strings."""
    # If first arg is a quoted string, find its end
    if text.startswith('"'):
        end_quote = text.index('"', 1)
        left = text[:end_quote + 1]
        right = text[end_quote + 1:].strip()
        return left, right
    # Otherwise split at first space
    parts = text.split(None, 1)
    if len(parts) == 2:
        return parts[0], parts[1]
    raise SyntaxError(f"CONCAT requires two arguments: {text}")


def split_map_items(text):
    """Split comma-separated map entries, respecting nested brackets, braces, and quotes."""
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
        elif char in ('[', '{'):
            depth += 1
            current.append(char)
        elif char in (']', '}'):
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

    # Index-dot access: list[index].key
    match = re.match(r'^(\w+)\[(.+)\]\.(\w+)$', text)
    if match:
        target = match.group(1)
        index_expr = parse_expression(match.group(2).strip())
        key = match.group(3)
        return {'type': 'index_dot', 'target': target, 'index': index_expr, 'key': key}

    # Dot access: map.key
    match = re.match(r'^(\w+)\.(\w+)$', text)
    if match:
        return {'type': 'dot_access', 'target': match.group(1), 'key': match.group(2)}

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
