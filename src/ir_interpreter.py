import re
import json
import os
import copy

MAX_LOOP_ITERATIONS = 10000


def execute(block, all_blocks=None, inputs=None):
    """Execute a parsed IR block and return the result."""
    print(f"[BLOCK] {block['name']}")
    print(f"[INTENT] {block['intent']}")
    print("---")

    variables = {}
    trace = []
    events = []

    # Validate and inject inputs
    if block['inputs']:
        validate_inputs(block, inputs or {}, variables, trace)
    elif inputs:
        # Block declares no inputs but some were provided -- inject them anyway
        for k, v in inputs.items():
            variables[k] = v

    return_value = execute_steps(block['steps'], variables, trace, all_blocks, events)

    # Display events if any were emitted
    if events:
        print("[EVENTS]")
        for event in events:
            if event['data'] is not None:
                print(f"  {event['name']}: {format_value(event['data'])}")
            else:
                print(f"  {event['name']}")

    # Run proof verification
    proof_passed = verify(block, return_value, variables, trace)

    return return_value, proof_passed


def validate_inputs(block, provided, variables, trace):
    """Validate provided inputs against block's INPUTS declaration and inject into variables."""
    declared = {inp['name']: inp['type'] for inp in block['inputs']}

    # Check for missing required inputs
    for name, declared_type in declared.items():
        if name not in provided:
            raise RuntimeError(
                f"INPUT: Missing required input '{name}' (type: {declared_type})"
            )
        value = provided[name]
        # Type-check the input
        if not check_type(value, declared_type):
            raise RuntimeError(
                f"INPUT: '{name}' expected type '{declared_type}', "
                f"got {type(value).__name__} ({value})"
            )
        variables[name] = value
        trace.append({
            'action': f"INPUT {name} = {format_value(value)} (type: {declared_type})",
            'snapshot': snapshot_vars(variables)
        })

    # Warn about unexpected inputs
    for name in provided:
        if name not in declared:
            print(f"  WARNING: Input '{name}' not declared in INPUTS section")


def execute_steps(steps, variables, trace, all_blocks=None, events=None):
    """Execute a list of steps. Returns the last RETURN value or None."""
    return_value = None

    for step in steps:
        action = step['action']
        on_fail = step.get('on_fail')

        if action == 'SET':
            try:
                value = evaluate(step['expression'], variables)
            except RuntimeError as e:
                if on_fail:
                    value = handle_on_fail(on_fail, variables, str(e), trace)
                else:
                    raise
            variables[step['target']] = value
            trace.append({
                'action': f"SET {step['target']} = {format_value(value)}",
                'snapshot': snapshot_vars(variables)
            })

        elif action == 'SET_KEY':
            target = step['target']
            key = step['key']
            if target not in variables:
                raise RuntimeError(f"SET_KEY: Variable '{target}' is not defined")
            if not isinstance(variables[target], dict):
                raise RuntimeError(f"SET_KEY: Variable '{target}' is not a map")
            value = evaluate(step['expression'], variables)
            variables[target][key] = value
            trace.append({
                'action': f"SET {target}.{key} = {format_value(value)}",
                'snapshot': snapshot_vars(variables)
            })

        elif action == 'VALIDATE':
            result = evaluate(step['condition'], variables)
            if result:
                trace.append({
                    'action': f"VALIDATE -> true",
                    'snapshot': snapshot_vars(variables)
                })
            else:
                trace.append({
                    'action': f"VALIDATE -> false (FAILED)",
                    'snapshot': snapshot_vars(variables)
                })
                if on_fail:
                    handle_on_fail(on_fail, variables, "Validation failed", trace)
                else:
                    raise RuntimeError("VALIDATE failed: condition is false")

        elif action == 'PRINT':
            target = step['target']
            if target not in variables:
                raise RuntimeError(
                    f"PRINT: Variable '{target}' is not defined"
                )
            print(format_value(variables[target]))
            trace.append({
                'action': f"PRINT {target}",
                'snapshot': snapshot_vars(variables)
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
                'snapshot': snapshot_vars(variables)
            })

        elif action == 'APPEND':
            target = step['target']
            if target not in variables:
                raise RuntimeError(
                    f"APPEND: Variable '{target}' is not defined"
                )
            if not isinstance(variables[target], list):
                raise RuntimeError(
                    f"APPEND: Variable '{target}' is not a list"
                )
            value = evaluate(step['expression'], variables)
            variables[target].append(value)
            trace.append({
                'action': f"APPEND {target} <- {format_value(value)}",
                'snapshot': snapshot_vars(variables)
            })

        elif action == 'REMOVE':
            target = step['target']
            if target not in variables:
                raise RuntimeError(
                    f"REMOVE: Variable '{target}' is not defined"
                )
            if not isinstance(variables[target], list):
                raise RuntimeError(
                    f"REMOVE: Variable '{target}' is not a list"
                )
            try:
                value = evaluate(step['expression'], variables)
                variables[target].remove(value)
            except (ValueError, RuntimeError) as e:
                if on_fail:
                    handle_on_fail(on_fail, variables, str(e), trace)
                else:
                    if isinstance(e, ValueError):
                        raise RuntimeError(f"REMOVE: Item not found in list '{target}'")
                    raise
            trace.append({
                'action': f"REMOVE {target} <- {format_value(value)}",
                'snapshot': snapshot_vars(variables)
            })

        elif action == 'SET_INDEX':
            target = step['target']
            if target not in variables:
                raise RuntimeError(f"SET_INDEX: Variable '{target}' is not defined")
            if not isinstance(variables[target], list):
                raise RuntimeError(f"SET_INDEX: Variable '{target}' is not a list")
            index = evaluate(step['index'], variables)
            if not isinstance(index, (int, float)):
                raise RuntimeError(f"SET_INDEX: Index must be a number, got {type(index)}")
            index = int(index)
            if index < 0 or index >= len(variables[target]):
                raise RuntimeError(
                    f"SET_INDEX: Index {index} out of range for list '{target}' (length {len(variables[target])})"
                )
            value = evaluate(step['expression'], variables)
            variables[target][index] = value
            trace.append({
                'action': f"SET {target}[{index}] = {format_value(value)}",
                'snapshot': snapshot_vars(variables)
            })

        elif action == 'SET_INDEX_KEY':
            target = step['target']
            if target not in variables:
                raise RuntimeError(f"SET_INDEX_KEY: Variable '{target}' is not defined")
            if not isinstance(variables[target], list):
                raise RuntimeError(f"SET_INDEX_KEY: Variable '{target}' is not a list")
            index = evaluate(step['index'], variables)
            if not isinstance(index, (int, float)):
                raise RuntimeError(f"SET_INDEX_KEY: Index must be a number, got {type(index)}")
            index = int(index)
            if index < 0 or index >= len(variables[target]):
                raise RuntimeError(
                    f"SET_INDEX_KEY: Index {index} out of range for list '{target}' (length {len(variables[target])})"
                )
            item = variables[target][index]
            if not isinstance(item, dict):
                raise RuntimeError(f"SET_INDEX_KEY: Element at index {index} of '{target}' is not a map")
            key = step['key']
            value = evaluate(step['expression'], variables)
            item[key] = value
            trace.append({
                'action': f"SET {target}[{index}].{key} = {format_value(value)}",
                'snapshot': snapshot_vars(variables)
            })

        elif action == 'PERSIST':
            source = step['source']
            store = step['store']
            if source not in variables:
                raise RuntimeError(f"PERSIST: Variable '{source}' is not defined")
            value = variables[source]
            try:
                store_dir = '.store'
                os.makedirs(store_dir, exist_ok=True)
                store_path = os.path.join(store_dir, f"{store}.json")
                with open(store_path, 'w') as f:
                    json.dump(value, f, indent=2)
                trace.append({
                    'action': f"PERSIST {source} -> \"{store}\"",
                    'snapshot': snapshot_vars(variables)
                })
            except (OSError, TypeError) as e:
                if on_fail:
                    handle_on_fail(on_fail, variables, str(e), trace)
                else:
                    raise RuntimeError(f"PERSIST failed: {e}")

        elif action == 'LOAD':
            target = step['target']
            store = step['store']
            try:
                store_path = os.path.join('.store', f"{store}.json")
                with open(store_path, 'r') as f:
                    value = json.load(f)
                variables[target] = value
                trace.append({
                    'action': f"LOAD {target} <- \"{store}\"",
                    'snapshot': snapshot_vars(variables)
                })
            except (OSError, json.JSONDecodeError) as e:
                if on_fail:
                    value = handle_on_fail(on_fail, variables, str(e), trace)
                    variables[target] = value
                else:
                    raise RuntimeError(f"LOAD failed: {e}")

        elif action == 'EMIT':
            event_name = step['event']
            data_var = step.get('data')
            data = None
            if data_var:
                if data_var not in variables:
                    raise RuntimeError(f"EMIT: Variable '{data_var}' is not defined")
                data = variables[data_var]
            event_entry = {'name': event_name, 'data': data}
            if events is not None:
                events.append(event_entry)
            trace.append({
                'action': f"EMIT \"{event_name}\"" + (f" {format_value(data)}" if data is not None else ""),
                'snapshot': snapshot_vars(variables)
            })

        elif action == 'READ_FILE':
            try:
                filepath = evaluate(step['path'], variables)
                with open(filepath, 'r') as f:
                    content = f.read()
                variables[step['target']] = content
                trace.append({
                    'action': f"READ_FILE {step['target']} <- \"{filepath}\"",
                    'snapshot': snapshot_vars(variables)
                })
            except (OSError, IOError) as e:
                if on_fail:
                    value = handle_on_fail(on_fail, variables, str(e), trace)
                    variables[step['target']] = value
                else:
                    raise RuntimeError(f"READ_FILE failed: {e}")

        elif action == 'WRITE_FILE':
            try:
                filepath = evaluate(step['path'], variables)
                source = step['source']
                if source not in variables:
                    raise RuntimeError(f"WRITE_FILE: Variable '{source}' is not defined")
                content = variables[source]
                with open(filepath, 'w') as f:
                    f.write(format_value(content) if not isinstance(content, str) else content)
                trace.append({
                    'action': f"WRITE_FILE \"{filepath}\" <- {source}",
                    'snapshot': snapshot_vars(variables)
                })
            except (OSError, IOError) as e:
                if on_fail:
                    handle_on_fail(on_fail, variables, str(e), trace)
                else:
                    raise RuntimeError(f"WRITE_FILE failed: {e}")

        elif action == 'CALL' or action == 'SET_CALL':
            block_name = step['block']
            if not all_blocks or block_name not in all_blocks:
                raise RuntimeError(f"CALL: Block '{block_name}' not found")

            called_block = all_blocks[block_name]

            call_vars = {}
            for arg_name, arg_expr in step['args'].items():
                call_vars[arg_name] = evaluate(arg_expr, variables)

            args_display = ", ".join(f"{k}={format_value(v)}" for k, v in call_vars.items())
            trace.append({
                'action': f"CALL {block_name}({args_display})",
                'snapshot': snapshot_vars(variables)
            })

            try:
                call_trace = []
                call_result = execute_steps(
                    called_block['steps'], call_vars, call_trace, all_blocks, events
                )
                trace.extend(call_trace)
            except RuntimeError as e:
                if on_fail:
                    call_result = handle_on_fail(on_fail, variables, str(e), trace)
                else:
                    raise

            if action == 'SET_CALL':
                variables[step['target']] = call_result
                trace.append({
                    'action': f"SET {step['target']} = {format_value(call_result)} (from {block_name})",
                    'snapshot': snapshot_vars(variables)
                })

        elif action == 'IF':
            condition_result = evaluate(step['condition'], variables)
            branch = "THEN" if condition_result else "ELSE"
            trace.append({
                'action': f"IF -> {format_value(condition_result)} -> {branch}",
                'snapshot': snapshot_vars(variables)
            })

            if condition_result:
                ret = execute_steps(step['then_steps'], variables, trace, all_blocks, events)
            else:
                ret = execute_steps(step['else_steps'], variables, trace, all_blocks, events)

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
                    'snapshot': snapshot_vars(variables)
                })
                ret = execute_steps(step['body_steps'], variables, trace, all_blocks, events)
                if ret is not None:
                    return_value = ret

        else:
            raise RuntimeError(f"Unknown action '{action}'")

    return return_value


def handle_on_fail(on_fail, variables, error_msg, trace):
    """Handle an ON_FAIL strategy. Returns a default value or raises."""
    strategy = on_fail['strategy']

    if strategy == 'ABORT':
        msg = on_fail['message']
        trace.append({
            'action': f"ON_FAIL ABORT: {msg} (cause: {error_msg})",
            'snapshot': snapshot_vars(variables)
        })
        raise RuntimeError(f"ABORT: {msg} (cause: {error_msg})")

    elif strategy == 'DEFAULT':
        value = evaluate(on_fail['expression'], variables)
        trace.append({
            'action': f"ON_FAIL DEFAULT: {format_value(value)} (cause: {error_msg})",
            'snapshot': snapshot_vars(variables)
        })
        return value

    raise RuntimeError(f"Unknown ON_FAIL strategy: {strategy}")


def evaluate(expression, variables):
    """Evaluate an expression and return the result."""

    if expression['type'] == 'literal':
        return expression['value']

    if expression['type'] == 'variable':
        name = expression['name']
        if name not in variables:
            raise RuntimeError(f"Variable '{name}' is not defined")
        return variables[name]

    if expression['type'] == 'list_literal':
        return [evaluate(item, variables) for item in expression['items']]

    if expression['type'] == 'map_literal':
        result = {}
        for pair in expression['pairs']:
            result[pair['key']] = evaluate(pair['value'], variables)
        return result

    if expression['type'] == 'dot_access':
        target = expression['target']
        if target not in variables:
            raise RuntimeError(f"Variable '{target}' is not defined")
        obj = variables[target]
        if not isinstance(obj, dict):
            raise RuntimeError(f"Variable '{target}' is not a map")
        key = expression['key']
        if key not in obj:
            raise RuntimeError(f"Key '{key}' not found in map '{target}'")
        return obj[key]

    if expression['type'] == 'index_dot':
        target = expression['target']
        if target not in variables:
            raise RuntimeError(f"Variable '{target}' is not defined")
        collection = variables[target]
        if not isinstance(collection, list):
            raise RuntimeError(f"Variable '{target}' is not a list")
        index = evaluate(expression['index'], variables)
        if not isinstance(index, (int, float)):
            raise RuntimeError(f"List index must be a number, got {type(index)}")
        index = int(index)
        if index < 0 or index >= len(collection):
            raise RuntimeError(
                f"Index {index} out of range for list '{target}' (length {len(collection)})"
            )
        item = collection[index]
        if not isinstance(item, dict):
            raise RuntimeError(f"Element at index {index} of '{target}' is not a map")
        key = expression['key']
        if key not in item:
            raise RuntimeError(f"Key '{key}' not found in element {index} of '{target}'")
        return item[key]

    if expression['type'] == 'keys':
        target = expression['target']
        if target not in variables:
            raise RuntimeError(f"Variable '{target}' is not defined")
        obj = variables[target]
        if not isinstance(obj, dict):
            raise RuntimeError(f"KEYS: Variable '{target}' is not a map")
        return list(obj.keys())

    if expression['type'] == 'has_key':
        target = expression['target']
        if target not in variables:
            raise RuntimeError(f"Variable '{target}' is not defined")
        obj = variables[target]
        if not isinstance(obj, dict):
            raise RuntimeError(f"HAS_KEY: Variable '{target}' is not a map")
        return expression['key'] in obj

    if expression['type'] == 'index':
        target = expression['target']
        if target not in variables:
            raise RuntimeError(f"Variable '{target}' is not defined")
        collection = variables[target]
        if not isinstance(collection, list):
            raise RuntimeError(f"Variable '{target}' is not a list")
        index = evaluate(expression['index'], variables)
        if not isinstance(index, (int, float)):
            raise RuntimeError(f"List index must be a number, got {type(index)}")
        index = int(index)
        if index < 0 or index >= len(collection):
            raise RuntimeError(
                f"Index {index} out of range for list '{target}' (length {len(collection)})"
            )
        return collection[index]

    if expression['type'] == 'length':
        target = expression['target']
        if target not in variables:
            raise RuntimeError(f"Variable '{target}' is not defined")
        collection = variables[target]
        if isinstance(collection, (list, dict, str)):
            return len(collection)
        raise RuntimeError(f"LENGTH: Variable '{target}' is not a list, map, or text")

    if expression['type'] == 'string_op':
        op = expression['op']

        if op == 'CONCAT':
            left = evaluate(expression['left'], variables)
            right = evaluate(expression['right'], variables)
            return str(left) + str(right)

        target = expression['target']
        if target not in variables:
            raise RuntimeError(f"{op}: Variable '{target}' is not defined")
        value = variables[target]

        if op == 'UPPER':
            if not isinstance(value, str):
                raise RuntimeError(f"UPPER: Variable '{target}' is not text")
            return value.upper()
        elif op == 'LOWER':
            if not isinstance(value, str):
                raise RuntimeError(f"LOWER: Variable '{target}' is not text")
            return value.lower()
        elif op == 'TRIM':
            if not isinstance(value, str):
                raise RuntimeError(f"TRIM: Variable '{target}' is not text")
            return value.strip()
        elif op == 'CONTAINS':
            if not isinstance(value, str):
                raise RuntimeError(f"CONTAINS: Variable '{target}' is not text")
            return expression['substring'] in value
        elif op == 'REPLACE':
            if not isinstance(value, str):
                raise RuntimeError(f"REPLACE: Variable '{target}' is not text")
            return value.replace(expression['old'], expression['new'])
        elif op == 'SPLIT':
            if not isinstance(value, str):
                raise RuntimeError(f"SPLIT: Variable '{target}' is not text")
            return value.split(expression['delimiter'])
        elif op == 'JOIN':
            if not isinstance(value, list):
                raise RuntimeError(f"JOIN: Variable '{target}' is not a list")
            return expression['delimiter'].join(str(item) for item in value)
        elif op == 'SUBSTRING':
            if not isinstance(value, str):
                raise RuntimeError(f"SUBSTRING: Variable '{target}' is not text")
            return value[expression['start']:expression['end']]

        raise RuntimeError(f"Unknown string operation: {op}")

    if expression['type'] == 'type_check':
        target = expression['target']
        if target not in variables:
            raise RuntimeError(f"Variable '{target}' is not defined")
        result = check_type(variables[target], expression['type_name'])
        if expression.get('negated'):
            return not result
        return result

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


def snapshot_vars(variables):
    """Deep copy variables for trace snapshot so mutations don't affect history."""
    return copy.deepcopy(variables)


def format_value(value):
    """Format a value for display."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, dict):
        pairs = ", ".join(f"{k}: {format_value(v)}" for k, v in value.items())
        return "{" + pairs + "}"
    if isinstance(value, list):
        items = ", ".join(format_value(v) for v in value)
        return f"[{items}]"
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

    # variable IS NOT empty
    match = re.match(r'^(\w+)\s+IS\s+NOT\s+empty$', condition)
    if match:
        var_name = match.group(1)
        actual = variables.get(var_name)
        if actual is None:
            return False
        if isinstance(actual, str):
            return len(actual) > 0
        if isinstance(actual, list):
            return len(actual) > 0
        return True

    # variable IS NOT type (negated type check)
    match = re.match(r'^(\w+)\s+IS\s+NOT\s+(\w+)$', condition)
    if match:
        var_name = match.group(1)
        expected_type = match.group(2)
        actual = variables.get(var_name)
        return not check_type(actual, expected_type)

    # variable IS type
    match = re.match(r'^(\w+)\s+IS\s+(\w+)$', condition)
    if match:
        var_name = match.group(1)
        expected_type = match.group(2)
        actual = variables.get(var_name)
        return check_type(actual, expected_type)

    # variable IN [values]
    match = re.match(r'^(\w+)\s+IN\s+\[(.+)\]$', condition)
    if match:
        var_name = match.group(1)
        actual = variables.get(var_name)
        items_text = match.group(2)
        items = []
        for item in items_text.split(','):
            items.append(parse_proof_value(item.strip()))
        return actual in items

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


def check_type(value, type_name):
    """Check if a value matches a named type, including semantic types."""
    if type_name == 'number':
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    elif type_name == 'text':
        return isinstance(value, str)
    elif type_name == 'boolean':
        return isinstance(value, bool)
    elif type_name == 'list':
        return isinstance(value, list)
    elif type_name == 'map':
        return isinstance(value, dict)
    elif type_name == 'email':
        if not isinstance(value, str):
            return False
        return bool(re.match(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$', value))
    elif type_name == 'url':
        if not isinstance(value, str):
            return False
        return bool(re.match(r'^https?://[a-zA-Z0-9.\-]+(?:\.[a-zA-Z]{2,})(?:/\S*)?$', value))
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
