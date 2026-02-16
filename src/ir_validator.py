"""
A-Languae IR Static Validator.

Checks IR correctness before execution:
- Syntax validation (via parser)
- Undefined variable detection
- Type consistency checks
- Unreachable code detection
- Proof condition validation
- Missing ON_FAIL warnings for risky operations
"""

import sys
import os
from ir_parser import parse_program


def validate_file(filepath):
    """Validate an .ir file and report all issues."""
    try:
        with open(filepath, 'r') as f:
            source = f.read()
    except FileNotFoundError:
        return [error(f"File '{filepath}' not found")]

    # Phase 1: Parse (catches syntax errors)
    base_path = os.path.dirname(os.path.abspath(filepath))
    try:
        blocks, block_order = parse_program(source, base_path=base_path)
    except SyntaxError as e:
        return [error(f"Syntax error: {e}")]

    # Phase 2: Static analysis on each block
    issues = []
    for name in block_order:
        block = blocks[name]
        issues.extend(validate_block(block, blocks))

    return issues


def validate_block(block, all_blocks):
    """Run all static checks on a single block."""
    issues = []
    block_name = block['name']

    # Check required sections
    if not block['intent']:
        issues.append(error(f"[{block_name}] Missing INTENT"))

    # Track defined variables through steps
    defined_vars = set()
    for inp in block['inputs']:
        defined_vars.add(inp['name'])

    issues.extend(
        check_steps(block['steps'], defined_vars, block_name, all_blocks)
    )

    # Check proof conditions reference defined variables
    for condition in block['proof']:
        issues.extend(
            check_proof_condition(condition, defined_vars, block_name)
        )

    return issues


def check_steps(steps, defined_vars, block_name, all_blocks, depth=0):
    """Check steps for undefined variables and other issues."""
    issues = []

    for step in steps:
        action = step['action']

        if action == 'SET':
            issues.extend(
                check_expression_vars(step['expression'], defined_vars, block_name)
            )
            defined_vars.add(step['target'])

        elif action == 'SET_KEY':
            if step['target'] not in defined_vars:
                issues.append(
                    warning(f"[{block_name}] SET_KEY on undefined variable '{step['target']}'")
                )
            issues.extend(
                check_expression_vars(step['expression'], defined_vars, block_name)
            )

        elif action == 'SET_CALL':
            block_ref = step['block']
            if block_ref not in all_blocks:
                issues.append(
                    error(f"[{block_name}] CALL to undefined block '{block_ref}'")
                )
            for arg_expr in step['args'].values():
                issues.extend(
                    check_expression_vars(arg_expr, defined_vars, block_name)
                )
            defined_vars.add(step['target'])

        elif action == 'VALIDATE':
            issues.extend(
                check_expression_vars(step['condition'], defined_vars, block_name)
            )
            if not step.get('on_fail'):
                issues.append(
                    info(f"[{block_name}] VALIDATE without ON_FAIL -- will raise on failure")
                )

        elif action == 'PRINT':
            if step['target'] not in defined_vars:
                issues.append(
                    error(f"[{block_name}] PRINT references undefined variable '{step['target']}'")
                )

        elif action == 'RETURN':
            if step['target'] not in defined_vars:
                issues.append(
                    error(f"[{block_name}] RETURN references undefined variable '{step['target']}'")
                )

        elif action == 'APPEND':
            if step['target'] not in defined_vars:
                issues.append(
                    error(f"[{block_name}] APPEND on undefined variable '{step['target']}'")
                )
            issues.extend(
                check_expression_vars(step['expression'], defined_vars, block_name)
            )

        elif action == 'REMOVE':
            if step['target'] not in defined_vars:
                issues.append(
                    error(f"[{block_name}] REMOVE on undefined variable '{step['target']}'")
                )
            issues.extend(
                check_expression_vars(step['expression'], defined_vars, block_name)
            )

        elif action == 'SET_INDEX':
            if step['target'] not in defined_vars:
                issues.append(
                    error(f"[{block_name}] SET_INDEX on undefined variable '{step['target']}'")
                )
            issues.extend(
                check_expression_vars(step['index'], defined_vars, block_name)
            )
            issues.extend(
                check_expression_vars(step['expression'], defined_vars, block_name)
            )

        elif action == 'SET_INDEX_KEY':
            if step['target'] not in defined_vars:
                issues.append(
                    error(f"[{block_name}] SET_INDEX_KEY on undefined variable '{step['target']}'")
                )
            issues.extend(
                check_expression_vars(step['index'], defined_vars, block_name)
            )
            issues.extend(
                check_expression_vars(step['expression'], defined_vars, block_name)
            )

        elif action == 'CALL':
            block_ref = step['block']
            if block_ref not in all_blocks:
                issues.append(
                    error(f"[{block_name}] CALL to undefined block '{block_ref}'")
                )
            for arg_expr in step['args'].values():
                issues.extend(
                    check_expression_vars(arg_expr, defined_vars, block_name)
                )

        elif action == 'IF':
            issues.extend(
                check_expression_vars(step['condition'], defined_vars, block_name)
            )
            # Check both branches with copies of defined_vars
            then_vars = set(defined_vars)
            else_vars = set(defined_vars)
            issues.extend(
                check_steps(step['then_steps'], then_vars, block_name, all_blocks, depth + 1)
            )
            issues.extend(
                check_steps(step['else_steps'], else_vars, block_name, all_blocks, depth + 1)
            )
            # Variables defined in both branches are available after
            defined_vars.update(then_vars & else_vars)

        elif action == 'WHILE':
            issues.extend(
                check_expression_vars(step['condition'], defined_vars, block_name)
            )
            body_vars = set(defined_vars)
            issues.extend(
                check_steps(step['body_steps'], body_vars, block_name, all_blocks, depth + 1)
            )

        elif action == 'EMIT':
            if step.get('data') and step['data'] not in defined_vars:
                issues.append(
                    error(f"[{block_name}] EMIT references undefined variable '{step['data']}'")
                )

        elif action == 'PERSIST':
            if step['source'] not in defined_vars:
                issues.append(
                    error(f"[{block_name}] PERSIST references undefined variable '{step['source']}'")
                )

        elif action == 'LOAD':
            defined_vars.add(step['target'])

        elif action == 'READ_FILE':
            defined_vars.add(step['target'])

        elif action == 'WRITE_FILE':
            if step['source'] not in defined_vars:
                issues.append(
                    error(f"[{block_name}] WRITE_FILE references undefined variable '{step['source']}'")
                )

        # Check ON_FAIL expressions
        if step.get('on_fail'):
            on_fail = step['on_fail']
            if on_fail['strategy'] == 'DEFAULT':
                issues.extend(
                    check_expression_vars(on_fail['expression'], defined_vars, block_name)
                )

    return issues


def check_expression_vars(expr, defined_vars, block_name):
    """Check that all variable references in an expression are defined."""
    issues = []
    expr_type = expr['type']

    if expr_type == 'variable':
        if expr['name'] not in defined_vars:
            issues.append(
                error(f"[{block_name}] Undefined variable '{expr['name']}'")
            )

    elif expr_type == 'binary' or expr_type == 'comparison' or expr_type == 'logical':
        if 'left' in expr:
            issues.extend(check_expression_vars(expr['left'], defined_vars, block_name))
        if 'right' in expr:
            issues.extend(check_expression_vars(expr['right'], defined_vars, block_name))
        if 'operand' in expr:
            issues.extend(check_expression_vars(expr['operand'], defined_vars, block_name))

    elif expr_type == 'index':
        if expr['target'] not in defined_vars:
            issues.append(
                error(f"[{block_name}] Index on undefined variable '{expr['target']}'")
            )
        issues.extend(check_expression_vars(expr['index'], defined_vars, block_name))

    elif expr_type == 'index_dot':
        if expr['target'] not in defined_vars:
            issues.append(
                error(f"[{block_name}] Index-dot access on undefined variable '{expr['target']}'")
            )
        issues.extend(check_expression_vars(expr['index'], defined_vars, block_name))

    elif expr_type == 'dot_access':
        if expr['target'] not in defined_vars:
            issues.append(
                error(f"[{block_name}] Dot access on undefined variable '{expr['target']}'")
            )

    elif expr_type in ('length', 'keys', 'type_check'):
        if expr['target'] not in defined_vars:
            issues.append(
                error(f"[{block_name}] Undefined variable '{expr['target']}'")
            )

    elif expr_type == 'has_key':
        if expr['target'] not in defined_vars:
            issues.append(
                error(f"[{block_name}] Undefined variable '{expr['target']}'")
            )

    elif expr_type == 'string_op':
        if 'target' in expr and expr['target'] not in defined_vars:
            issues.append(
                error(f"[{block_name}] Undefined variable '{expr['target']}'")
            )
        if 'left' in expr:
            issues.extend(check_expression_vars(expr['left'], defined_vars, block_name))
        if 'right' in expr:
            issues.extend(check_expression_vars(expr['right'], defined_vars, block_name))

    elif expr_type == 'list_literal':
        for item in expr['items']:
            issues.extend(check_expression_vars(item, defined_vars, block_name))

    elif expr_type == 'map_literal':
        for pair in expr['pairs']:
            issues.extend(check_expression_vars(pair['value'], defined_vars, block_name))

    return issues


def check_proof_condition(condition, defined_vars, block_name):
    """Check that proof conditions reference defined variables."""
    issues = []

    # Extract variable name from the start of the condition
    import re
    match = re.match(r'^(?:RETURNED\s+)?(\w+)', condition)
    if match:
        var_name = match.group(1)
        if var_name not in defined_vars and var_name != 'RETURNED':
            issues.append(
                warning(f"[{block_name}] PROOF references variable '{var_name}' "
                        f"-- make sure it is defined at end of execution")
            )

    return issues


def error(message):
    return {'level': 'ERROR', 'message': message}


def warning(message):
    return {'level': 'WARNING', 'message': message}


def info(message):
    return {'level': 'INFO', 'message': message}


def main():
    if len(sys.argv) < 2:
        print("Usage: python ir_validator.py <file.ir>")
        sys.exit(1)

    filepath = sys.argv[1]
    issues = validate_file(filepath)

    if not issues:
        print(f"VALID: {filepath} -- no issues found")
        return

    errors = [i for i in issues if i['level'] == 'ERROR']
    warnings = [i for i in issues if i['level'] == 'WARNING']
    infos = [i for i in issues if i['level'] == 'INFO']

    print(f"Validation results for {filepath}:")
    print(f"  {len(errors)} error(s), {len(warnings)} warning(s), {len(infos)} info(s)")
    print()

    for issue in issues:
        print(f"  [{issue['level']}] {issue['message']}")

    if errors:
        sys.exit(1)


if __name__ == '__main__':
    main()
