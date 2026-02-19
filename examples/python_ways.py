"""
Multiple Python approaches to the exact same logic.
All produce identical results. An LLM must choose one.
"""

# ============================================================
# WAY 1: Imperative (closest to IR / BASIC style)
# ============================================================
def way1_imperative():
    todos = []
    todos.append({"task": "buy milk", "done": False})
    todos.append({"task": "write code", "done": False})
    todos.append({"task": "read book", "done": False})

    todos[1]["done"] = True
    todos[2] = {"task": "go for a walk", "done": False}

    if todos[1]["done"] == True:
        status = "second task is done"
    else:
        status = "second task is not done"

    first = todos[0]
    todos.remove(first)
    count = len(todos)
    return todos, count, status


# ============================================================
# WAY 2: List literal + ternary
# ============================================================
def way2_literal():
    todos = [
        {"task": "buy milk", "done": False},
        {"task": "write code", "done": False},
        {"task": "read book", "done": False},
    ]

    todos[1]["done"] = True
    todos[2] = {"task": "go for a walk", "done": False}

    status = "second task is done" if todos[1]["done"] else "second task is not done"

    del todos[0]
    count = len(todos)
    return todos, count, status


# ============================================================
# WAY 3: Dataclass + list comprehension
# ============================================================
from dataclasses import dataclass, field

@dataclass
class Todo:
    task: str
    done: bool = False

def way3_dataclass():
    todos = [
        Todo("buy milk"),
        Todo("write code"),
        Todo("read book"),
    ]

    todos[1].done = True
    todos[2] = Todo("go for a walk")

    status = "second task is done" if todos[1].done else "second task is not done"

    todos = [t for i, t in enumerate(todos) if i != 0]
    count = len(todos)
    # Convert back to dicts for same output
    result = [{"task": t.task, "done": t.done} for t in todos]
    return result, count, status


# ============================================================
# WAY 4: Named tuples + functional style
# ============================================================
from typing import NamedTuple

class TodoItem(NamedTuple):
    task: str
    done: bool = False

def way4_functional():
    todos = list(map(lambda t: {"task": t[0], "done": t[1]}, [
        ("buy milk", False),
        ("write code", False),
        ("read book", False),
    ]))

    todos[1] = {**todos[1], "done": True}
    todos[2] = {"task": "go for a walk", "done": False}

    status = "second task is done" if todos[1]["done"] else "second task is not done"

    todos = todos[1:]  # slice off first
    count = len(todos)
    return todos, count, status


# ============================================================
# WAY 5: Class with methods
# ============================================================
class TodoList:
    def __init__(self):
        self.items = []

    def add(self, task):
        self.items.append({"task": task, "done": False})

    def mark_done(self, index):
        self.items[index]["done"] = True

    def replace(self, index, task):
        self.items[index] = {"task": task, "done": False}

    def remove_first(self):
        self.items.pop(0)

    def check_status(self, index):
        return "second task is done" if self.items[index]["done"] else "second task is not done"

def way5_class():
    tl = TodoList()
    tl.add("buy milk")
    tl.add("write code")
    tl.add("read book")

    tl.mark_done(1)
    tl.replace(2, "go for a walk")
    status = tl.check_status(1)
    tl.remove_first()
    count = len(tl.items)
    return tl.items, count, status


# ============================================================
# WAY 6: Dict-based with ID keys (different data model entirely)
# ============================================================
def way6_dict_model():
    todos = {
        0: {"task": "buy milk", "done": False},
        1: {"task": "write code", "done": False},
        2: {"task": "read book", "done": False},
    }

    todos[1]["done"] = True
    todos[2] = {"task": "go for a walk", "done": False}

    status = "second task is done" if todos[1]["done"] else "second task is not done"

    del todos[0]
    count = len(todos)
    # Convert to list for same output
    result = list(todos.values())
    return result, count, status


# ============================================================
# WAY 7: Pydantic-style (if you had the dependency)
# ============================================================
# from pydantic import BaseModel
# class Todo(BaseModel):
#     task: str
#     done: bool = False
# ... same structure as dataclass but with validation


# ============================================================
# Verify all ways produce identical results
# ============================================================
if __name__ == "__main__":
    results = {
        "way1_imperative": way1_imperative(),
        "way2_literal": way2_literal(),
        "way3_dataclass": way3_dataclass(),
        "way4_functional": way4_functional(),
        "way5_class": way5_class(),
        "way6_dict_model": way6_dict_model(),
    }

    # Check all produce same result
    expected_todos = [
        {"task": "write code", "done": True},
        {"task": "go for a walk", "done": False}
    ]
    expected_count = 2
    expected_status = "second task is done"

    for name, (todos, count, status) in results.items():
        match = (todos == expected_todos and count == expected_count and status == expected_status)
        print(f"  {name}: {'PASS' if match else 'FAIL'}")
        if not match:
            print(f"    got: {todos}, {count}, {status}")
