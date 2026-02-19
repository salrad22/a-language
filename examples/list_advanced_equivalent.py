"""Demonstrate advanced list operations with maps."""


def format_value(value):
    """Format values to match IR output style."""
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


def list_advanced():
    """Intent: demonstrate advanced list operations with maps."""
    print("[BLOCK] list_advanced")
    print("[INTENT] demonstrate advanced list operations with maps")
    print("---")

    # Steps 1-5: build list of todo maps
    todos = []
    todos.append({"task": "buy milk", "done": False})
    todos.append({"task": "write code", "done": False})
    todos.append({"task": "read book", "done": False})
    print(format_value(todos))

    # Step 6-7: mark second todo as done
    todos[1]["done"] = True
    print(format_value(todos))

    # Step 8-9: replace third todo
    todos[2] = {"task": "go for a walk", "done": False}
    print(format_value(todos))

    # Steps 10-15: check condition
    if todos[1]["done"] == True:
        status = "second task is done"
    else:
        status = "second task is not done"
    print(status)

    # Steps 16-18: remove first todo
    first = todos[0]
    todos.remove(first)
    print(format_value(todos))

    # Steps 19-21: count and return
    count = len(todos)
    print(count)

    # Proof verification
    print("---")
    print("[PROOF]")
    print(f"  {'PASS' if isinstance(todos, list) else 'FAIL'}: todos IS list")
    print(f"  {'PASS' if count == 2 else 'FAIL'}: count = 2")
    print(f"  {'PASS' if status == 'second task is done' else 'FAIL'}: status = \"second task is done\"")
    print("---")
    print(f"[RESULT] {format_value(todos)}")

    return todos


if __name__ == "__main__":
    list_advanced()
