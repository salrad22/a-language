"""
A-Languae IR-to-Natural-Language Explainer.

Translates .ir files into readable natural language descriptions.
Closes the loop: Human -> LLM -> IR -> Explainer -> Human.
"""

import sys
import os
from ir_parser import parse_program


def explain_file(filepath):
    """Read and explain an .ir file."""
    try:
        with open(filepath, 'r') as f:
            source = f.read()
    except FileNotFoundError:
        return f"Error: File '{filepath}' not found"

    base_path = os.path.dirname(os.path.abspath(filepath))
    try:
        blocks, block_order = parse_program(source, base_path=base_path)
    except SyntaxError as e:
        return f"Error: Cannot parse file -- {e}"

    lines = []
    lines.append(f"# Program Explanation: {os.path.basename(filepath)}")
    lines.append(f"This program contains {len(block_order)} block(s).\n")

    # Identify entry point
    entry = block_order[-1]
    if len(block_order) > 1:
        helpers = [n for n in block_order if n != entry]
        lines.append(f"Entry point: **{entry}**")
        lines.append(f"Helper blocks: {', '.join(helpers)}\n")

    for name in block_order:
        block = blocks[name]
        lines.append(explain_block(block, is_entry=(name == entry)))
        lines.append("")

    return "\n".join(lines)


def explain_block(block, is_entry=False):
    """Explain a single block in natural language."""
    lines = []
    entry_tag = " (entry point)" if is_entry else ""
    lines.append(f"## Block: {block['name']}{entry_tag}")
    lines.append(f"**Purpose:** {block['intent']}\n")

    # Inputs
    if block['inputs']:
        lines.append("**Inputs:**")
        for inp in block['inputs']:
            lines.append(f"  - `{inp['name']}` ({inp['type']})")
        lines.append("")
    else:
        lines.append("**Inputs:** None\n")

    # Output
    if block['output']:
        lines.append("**Output:**")
        for name, type_name in block['output'].items():
            lines.append(f"  - `{name}` ({type_name})")
        lines.append("")

    # Steps
    lines.append("**What it does:**")
    step_explanations = explain_steps(block['steps'], indent=1)
    lines.extend(step_explanations)
    lines.append("")

    # Proof
    if block['proof']:
        lines.append("**Verification:**")
        lines.append("After execution, the program verifies that:")
        for condition in block['proof']:
            lines.append(f"  - {explain_proof(condition)}")
        lines.append("")

    return "\n".join(lines)


def explain_steps(steps, indent=1):
    """Explain a list of steps in natural language."""
    lines = []
    prefix = "  " * indent

    for i, step in enumerate(steps, 1):
        action = step['action']

        if action == 'SET':
            target = step['target']
            expr = explain_expression(step['expression'])
            lines.append(f"{prefix}{i}. Set `{target}` to {expr}")

        elif action == 'SET_KEY':
            target = step['target']
            key = step['key']
            expr = explain_expression(step['expression'])
            lines.append(f"{prefix}{i}. Set `{target}.{key}` to {expr}")

        elif action == 'SET_CALL':
            target = step['target']
            block = step['block']
            args = explain_call_args(step['args'])
            lines.append(f"{prefix}{i}. Call `{block}`{args} and store the result in `{target}`")

        elif action == 'VALIDATE':
            cond = explain_expression(step['condition'])
            on_fail = explain_on_fail(step.get('on_fail'))
            lines.append(f"{prefix}{i}. Validate that {cond}{on_fail}")

        elif action == 'PRINT':
            lines.append(f"{prefix}{i}. Print the value of `{step['target']}`")

        elif action == 'RETURN':
            lines.append(f"{prefix}{i}. Return `{step['target']}` as the result")

        elif action == 'APPEND':
            target = step['target']
            expr = explain_expression(step['expression'])
            lines.append(f"{prefix}{i}. Append {expr} to the list `{target}`")

        elif action == 'REMOVE':
            target = step['target']
            expr = explain_expression(step['expression'])
            lines.append(f"{prefix}{i}. Remove {expr} from the list `{target}`")

        elif action == 'SET_INDEX':
            target = step['target']
            idx = explain_expression(step['index'])
            expr = explain_expression(step['expression'])
            lines.append(f"{prefix}{i}. Set element {idx} of `{target}` to {expr}")

        elif action == 'SET_INDEX_KEY':
            target = step['target']
            idx = explain_expression(step['index'])
            key = step['key']
            expr = explain_expression(step['expression'])
            lines.append(f"{prefix}{i}. Set `{target}[{idx}].{key}` to {expr}")

        elif action == 'CALL':
            block = step['block']
            args = explain_call_args(step['args'])
            lines.append(f"{prefix}{i}. Call `{block}`{args}")

        elif action == 'IF':
            cond = explain_expression(step['condition'])
            lines.append(f"{prefix}{i}. If {cond}:")
            then_lines = explain_steps(step['then_steps'], indent + 1)
            lines.extend(then_lines)
            if step['else_steps']:
                lines.append(f"{prefix}   Otherwise:")
                else_lines = explain_steps(step['else_steps'], indent + 1)
                lines.extend(else_lines)

        elif action == 'WHILE':
            cond = explain_expression(step['condition'])
            lines.append(f"{prefix}{i}. Repeat while {cond}:")
            body_lines = explain_steps(step['body_steps'], indent + 1)
            lines.extend(body_lines)

        elif action == 'EMIT':
            event = step['event']
            data = step.get('data')
            if data:
                lines.append(f"{prefix}{i}. Emit event \"{event}\" with data from `{data}`")
            else:
                lines.append(f"{prefix}{i}. Emit event \"{event}\"")

        elif action == 'PERSIST':
            lines.append(f"{prefix}{i}. Save `{step['source']}` to persistent store \"{step['store']}\"")

        elif action == 'LOAD':
            lines.append(f"{prefix}{i}. Load `{step['target']}` from persistent store \"{step['store']}\"")

        elif action == 'READ_FILE':
            path = explain_expression(step['path'])
            lines.append(f"{prefix}{i}. Read file at {path} into `{step['target']}`")

        elif action == 'WRITE_FILE':
            path = explain_expression(step['path'])
            lines.append(f"{prefix}{i}. Write `{step['source']}` to file at {path}")

        # Add ON_FAIL note if present
        if action != 'VALIDATE' and step.get('on_fail'):
            on_fail = explain_on_fail(step['on_fail'])
            lines.append(f"{prefix}   {on_fail.strip(' ;')}")

    return lines


def explain_expression(expr):
    """Convert an expression AST back to readable text."""
    if expr['type'] == 'literal':
        val = expr['value']
        if isinstance(val, str):
            return f'"{val}"'
        if isinstance(val, bool):
            return 'true' if val else 'false'
        if isinstance(val, list) and len(val) == 0:
            return 'an empty list'
        return str(val)

    if expr['type'] == 'variable':
        return f"`{expr['name']}`"

    if expr['type'] == 'binary':
        left = explain_expression(expr['left'])
        right = explain_expression(expr['right'])
        op_words = {'+': 'plus', '-': 'minus', '*': 'times', '/': 'divided by'}
        op = op_words.get(expr['operator'], expr['operator'])
        return f"{left} {op} {right}"

    if expr['type'] == 'comparison':
        left = explain_expression(expr['left'])
        right = explain_expression(expr['right'])
        op_words = {'>': 'is greater than', '<': 'is less than',
                    '>=': 'is at least', '<=': 'is at most',
                    '==': 'equals', '!=': 'is not equal to'}
        op = op_words.get(expr['operator'], expr['operator'])
        return f"{left} {op} {right}"

    if expr['type'] == 'logical':
        op = expr['operator']
        if op == 'NOT':
            operand = explain_expression(expr['operand'])
            return f"not ({operand})"
        left = explain_expression(expr['left'])
        right = explain_expression(expr['right'])
        return f"{left} {op.lower()} {right}"

    if expr['type'] == 'type_check':
        target = expr['target']
        type_name = expr['type_name']
        neg = " not" if expr.get('negated') else ""
        return f"`{target}` is{neg} a valid {type_name}"

    if expr['type'] == 'list_literal':
        items = [explain_expression(item) for item in expr['items']]
        return f"a list [{', '.join(items)}]"

    if expr['type'] == 'map_literal':
        pairs = [f"{p['key']}: {explain_expression(p['value'])}" for p in expr['pairs']]
        return f"a map {{{', '.join(pairs)}}}"

    if expr['type'] == 'index':
        idx = explain_expression(expr['index'])
        return f"element {idx} of `{expr['target']}`"

    if expr['type'] == 'index_dot':
        idx = explain_expression(expr['index'])
        return f"the `{expr['key']}` of element {idx} of `{expr['target']}`"

    if expr['type'] == 'dot_access':
        return f"`{expr['target']}.{expr['key']}`"

    if expr['type'] == 'length':
        return f"the length of `{expr['target']}`"

    if expr['type'] == 'keys':
        return f"the keys of `{expr['target']}`"

    if expr['type'] == 'has_key':
        return f"`{expr['target']}` has key \"{expr['key']}\""

    if expr['type'] == 'string_op':
        op = expr['op']
        if op == 'UPPER':
            return f"`{expr['target']}` in uppercase"
        elif op == 'LOWER':
            return f"`{expr['target']}` in lowercase"
        elif op == 'TRIM':
            return f"`{expr['target']}` with whitespace trimmed"
        elif op == 'CONCAT':
            left = explain_expression(expr['left'])
            right = explain_expression(expr['right'])
            return f"{left} concatenated with {right}"
        elif op == 'CONTAINS':
            return f"`{expr['target']}` contains \"{expr['substring']}\""
        elif op == 'REPLACE':
            return f"`{expr['target']}` with \"{expr['old']}\" replaced by \"{expr['new']}\""
        elif op == 'SPLIT':
            return f"`{expr['target']}` split by \"{expr['delimiter']}\""
        elif op == 'JOIN':
            return f"`{expr['target']}` joined with \"{expr['delimiter']}\""
        elif op == 'SUBSTRING':
            return f"substring of `{expr['target']}` from {expr['start']} to {expr['end']}"

    return str(expr)


def explain_call_args(args):
    """Explain CALL arguments."""
    if not args:
        return ""
    parts = []
    for name, expr in args.items():
        parts.append(f"{name}={explain_expression(expr)}")
    return f" with {', '.join(parts)}"


def explain_on_fail(on_fail):
    """Explain an ON_FAIL strategy."""
    if not on_fail:
        return ""
    strategy = on_fail['strategy']
    if strategy == 'ABORT':
        return f"; on failure: abort with \"{on_fail['message']}\""
    elif strategy == 'DEFAULT':
        expr = explain_expression(on_fail['expression'])
        return f"; on failure: use default value {expr}"
    return ""


def explain_proof(condition):
    """Explain a proof condition in natural language."""
    import re

    match = re.match(r'^RETURNED\s+(\w+)\s*=\s*(.*)', condition)
    if match:
        return f"the returned value of `{match.group(1)}` equals {match.group(2).strip()}"

    match = re.match(r'^(\w+)\s+IS\s+NOT\s+empty$', condition)
    if match:
        return f"`{match.group(1)}` is not empty"

    match = re.match(r'^(\w+)\s+IS\s+NOT\s+(\w+)$', condition)
    if match:
        return f"`{match.group(1)}` is not of type {match.group(2)}"

    match = re.match(r'^(\w+)\s+IS\s+(\w+)$', condition)
    if match:
        return f"`{match.group(1)}` is of type {match.group(2)}"

    match = re.match(r'^(\w+)\s+IN\s+\[(.+)\]$', condition)
    if match:
        return f"`{match.group(1)}` is one of [{match.group(2)}]"

    match = re.match(r'^(\w+)\s*([><=!]+)\s*(.+)$', condition)
    if match:
        var = match.group(1)
        op = match.group(2)
        val = match.group(3).strip()
        op_words = {'>': 'is greater than', '<': 'is less than',
                    '>=': 'is at least', '<=': 'is at most',
                    '!=': 'is not equal to', '=': 'equals'}
        return f"`{var}` {op_words.get(op, op)} {val}"

    return condition


def main():
    if len(sys.argv) < 2:
        print("Usage: python ir_explainer.py <file.ir>")
        sys.exit(1)

    filepath = sys.argv[1]
    explanation = explain_file(filepath)
    print(explanation)


if __name__ == '__main__':
    main()
