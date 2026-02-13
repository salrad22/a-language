import re

MAX_LOOP_ITERATIONS = 10000


def execute(block):
    """Execute a parsed IR block and return the result."""
    print(f"[BLOCK] {block['name']}")
    print(f"[INTENT] {block['intent']}")
    print("---")

    variables = {}
    trace = []

    return_value = execute_steps(block['steps'], variables, trace)

    # Run proof verification
    proof_passed = verify(block, return_value, variables, trace)

    return return_value, proof_passed


def execute_steps(steps, variables, trace):
    """Execute a list of steps. Returns the last RETURN value or None."""
    return_value = None

    for step in steps:
        action = step['action']

        if action == 'SET':
            value = evaluate(step['expression'], variables)
            variables[step['target']] = value
            trace.append({
                'action': f"SET {step['target']} = {format_value(value)}",
                'snapshot': dict(variables)
            })

        elif action == 'PRINT':
            target = step['target']
            if target not in variables:
                raise RuntimeError(
                    f"PRINT: Variable '{target}' is not defined"
                )
            print(format_value(variables[target]))
            trace.append({
                'action': f"PRINT {target}",
                'snapshot': dict(variables)
            })

        elif action == 'RETURN':
            target = step['target']
            if target not in variables:
                raise RuntimeError(
                    f"RETURN: Variable '{target}' is not defined"
                )
            return_value = variables[target]
            trace.append({
                'action': f"RETURN {target} ({format_value(return_value)})",
                'snapshot': dict(variables)
            })

        elif action == 'IF':
            condition_result = evaluate(step['condition'], variables)
            branch = "THEN" if condition_result else "ELSE"
            trace.append({
                'action': f"IF -> {format_value(condition_result)} -> {branch}",
                'snapshot': dict(variables)
            })

            if condition_result:
                ret = execute_steps(step['then_steps'], variables, trace)
            else:
                ret = execute_steps(step['else_steps'], variables, trace)

            if ret is not None:
                return_value = ret

        elif action == 'WHILE':
            iteration = 0
            while evaluate(step['condition'], variables):
                iteration += 1
                if iteration > MAX_LOOP_ITERATIONS:
                    raise RuntimeError(
                        f"WHILE loop exceeded {MAX_LOOP_ITERATIONS} iterations"
                    )
                trace.append({
                    'action': f"WHILE iteration {iteration}",
                    'snapshot': dict(variables)
                })
                ret = execute_steps(step['body_steps'], variables, trace)
                if ret is not None:
                    return_value = ret

        else:
            raise RuntimeError(f"Unknown action '{action}'")

    return return_value


def evaluate(expression, variables):
    """Evaluate an expression and return the result."""

    if expression['type'] == 'literal':
        return expression['value']

    if expression['type'] == 'variable':
        name = expression['name']
        if name not in variables:
            raise RuntimeError(f"Variable '{name}' is not defined")
        return variables[name]

    if expression['type'] == 'binary':
        left = evaluate(expression['left'], variables)
        right = evaluate(expression['right'], variables)
        op = expression['operator']

        if op == '+':
            return left + right
        elif op == '-':
            return left - right
        elif op == '*':
            return left * right
        elif op == '/':
            if right == 0:
                raise RuntimeError("Division by zero")
            return left / right

    if expression['type'] == 'comparison':
        left = evaluate(expression['left'], variables)
        right = evaluate(expression['right'], variables)
        op = expression['operator']

        if op == '>':
            return left > right
        elif op == '<':
            return left < right
        elif op == '>=':
            return left >= right
        elif op == '<=':
            return left <= right
        elif op == '==':
            return left == right
        elif op == '!=':
            return left != right

    if expression['type'] == 'logical':
        op = expression['operator']

        if op == 'NOT':
            operand = evaluate(expression['operand'], variables)
            return not operand

        left = evaluate(expression['left'], variables)
        right = evaluate(expression['right'], variables)

        if op == 'AND':
            return left and right
        elif op == 'OR':
            return left or right

    raise RuntimeError(f"Unknown expression type: {expression['type']}")


def format_value(value):
    """Format a value for display."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return str(value)


def verify(block, return_value, variables, trace):
    """Verify proof conditions after execution."""
    if not block['proof']:
        return True

    print("---")
    print("[PROOF]")

    all_passed = True

    for condition in block['proof']:
        passed = check_condition(condition, return_value, variables)
        status = "PASS" if passed else "FAIL"
        print(f"  {status}: {condition}")
        if not passed:
            all_passed = False

    # On failure, display the execution trace
    if not all_passed:
        print("")
        print("[TRACE] Execution history:")
        for entry in trace:
            print(f"  {entry['action']}")
            for var, val in entry['snapshot'].items():
                print(f"    {var} = {format_value(val)}")

    return all_passed


def check_condition(condition, return_value, variables):
    """Evaluate a single proof condition."""

    # RETURNED variable = value
    match = re.match(r'RETURNED\s+(\w+)\s*=\s*(.*)', condition)
    if match:
        var_name = match.group(1)
        expected = parse_proof_value(match.group(2).strip())
        actual = variables.get(var_name)
        return values_equal(actual, expected)

    # Two-char comparison operators (check before single-char)
    for op_str, op_fn in [('>=', lambda a, b: a >= b),
                          ('<=', lambda a, b: a <= b),
                          ('!=', lambda a, b: a != b)]:
        match = re.match(rf'^(\w+)\s*{re.escape(op_str)}\s*(.+)$', condition)
        if match:
            var_name = match.group(1)
            expected = parse_proof_value(match.group(2).strip())
            actual = variables.get(var_name)
            if actual is None:
                return False
            return op_fn(actual, expected)

    # variable > value
    match = re.match(r'^(\w+)\s*>\s*(.+)$', condition)
    if match:
        var_name = match.group(1)
        expected = parse_proof_value(match.group(2).strip())
        actual = variables.get(var_name)
        if actual is None:
            return False
        return actual > expected

    # variable < value
    match = re.match(r'^(\w+)\s*<\s*(.+)$', condition)
    if match:
        var_name = match.group(1)
        expected = parse_proof_value(match.group(2).strip())
        actual = variables.get(var_name)
        if actual is None:
            return False
        return actual < expected

    # variable = value (general equality)
    match = re.match(r'^(\w+)\s*=\s*(.+)$', condition)
    if match:
        var_name = match.group(1)
        expected = parse_proof_value(match.group(2).strip())
        actual = variables.get(var_name)
        return values_equal(actual, expected)

    print(f"  WARNING: Cannot verify condition: {condition}")
    return False


def parse_proof_value(text):
    """Parse a value from a proof condition."""

    # String literal
    match = re.match(r'^"(.*)"$', text)
    if match:
        return match.group(1)

    # Boolean
    if text == 'true':
        return True
    if text == 'false':
        return False

    # Number
    try:
        if '.' in text:
            return float(text)
        return int(text)
    except ValueError:
        pass

    return text


def values_equal(actual, expected):
    """Compare two values, handling int/float equivalence."""
    if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        return actual == expected
    return actual == expected
