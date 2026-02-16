# A-Languae Project

## What This Is
A-Languae is an intermediate representation (IR) language designed for the LLM-to-machine interface. You (the LLM) generate precise IR code from natural language, then execute it with full traceability.

## A-Languae Generation Workflow

When the user describes a task in natural language (e.g., "calculate compound interest on $1000 at 5% for 10 years"), follow this workflow:

1. **Generate**: Write a `.ir` file implementing the task, save it to `examples/generated/<descriptive_name>.ir`
2. **Validate**: Run `venv/Scripts/python.exe src/ir_validator.py examples/generated/<name>.ir`
3. **Fix**: If validation fails, fix the `.ir` file and re-validate
4. **Execute**: Run `venv/Scripts/python.exe src/main.py examples/generated/<name>.ir [inputs]`
5. **Explain**: If the user wants clarification, run `venv/Scripts/python.exe src/ir_explainer.py examples/generated/<name>.ir`

Always show the user the generated `.ir` code and the execution results.

## A-Languae Syntax Reference

### Program Structure
```
IMPORT "path/to/other.ir"    # optional, load blocks from other files

BLOCK block_name
  INTENT: "why this block exists"

  INPUTS:
    param1: type
    param2: type
  # or: INPUTS: none

  OUTPUT:
    result: type

  STEPS:
    1. step one
    2. step two
       ON_FAIL -> strategy    # optional, attaches to previous step
    3. step three

  PROOF:                      # optional but recommended
    - condition1
    - condition2
```

### Data Types
- `text` -- string literals: `"hello"`
- `number` -- integer or decimal: `42`, `3.14`
- `boolean` -- `true`, `false`
- `list` -- ordered collection: `[1, 2, 3]`
- `map` -- key-value pairs: `{name: "Rasha", age: 30}`
- Semantic types for validation: `email`, `url`

### Step Types
| Step | Syntax | Description |
|------|--------|-------------|
| SET | `SET var = expression` | Assign a value |
| SET key | `SET map.key = expression` | Set a map key |
| SET index | `SET list[i] = expression` | Set a list element by index |
| SET index key | `SET list[i].key = expression` | Set a key on a list element |
| SET CALL | `SET var = CALL block WITH arg=val` | Call block and store result |
| VALIDATE | `VALIDATE condition` | Assert condition is true |
| PRINT | `PRINT var` | Output variable to console |
| RETURN | `RETURN var` | Return value from block |
| APPEND | `APPEND list_var expression` | Add to list |
| REMOVE | `REMOVE list_var expression` | Remove first matching item from list |
| CALL | `CALL block WITH arg=val` | Call another block |
| IF | `IF condition THEN ... ELSE ... ENDIF` | Conditional (all lines numbered) |
| WHILE | `WHILE condition DO ... ENDWHILE` | Loop (all lines numbered) |
| EMIT | `EMIT "event_name" var` | Emit a named event |
| PERSIST | `PERSIST var TO "store"` | Save to JSON store |
| LOAD | `LOAD var FROM "store"` | Load from JSON store |
| READ_FILE | `READ_FILE var "path"` | Read file contents |
| WRITE_FILE | `WRITE_FILE "path" var` | Write to file |
| ON_FAIL | `ON_FAIL -> ABORT "msg"` or `ON_FAIL -> DEFAULT expr` | Error handler (unnumbered, attaches to previous step) |

### Expression Types
- **Literals**: `"hello"`, `42`, `3.14`, `true`, `false`, `[1, 2]`, `{k: "v"}`
- **Variables**: `x`, `name`, `my_list`
- **Arithmetic**: `x + y`, `a - b`, `n * 2`, `total / count`
- **Comparison**: `x > 5`, `name != ""`, `age >= 18`, `x == y`, `a <= b`
- **Logical**: `x > 0 AND y > 0`, `a OR b`, `NOT done`
- **Type check**: `x IS number`, `email IS email`, `val IS NOT empty`
- **String ops**: `UPPER var`, `LOWER var`, `TRIM var`, `CONCAT expr1 expr2`, `CONTAINS var "sub"`, `REPLACE var "old" "new"`, `SPLIT var ","`, `JOIN var " "`, `SUBSTRING var 0 5`
- **Collection ops**: `LENGTH var`, `KEYS var`, `HAS_KEY var "key"`, `var[index]`, `var.key`
- **Chained access**: `list[i].key` (read a key from a list element)

### Proof Conditions (each line starts with `- `)
- `var = value` -- equality
- `var > value`, `var < value`, `var >= value`, `var <= value`, `var != value`
- `RETURNED var = value` -- check return value
- `var IS type` -- type check (number, text, boolean, list, map, email, url)
- `var IS NOT type` -- negated type check
- `var IS NOT empty` -- existence check
- `var IN [val1, val2, val3]` -- membership

### Critical Rules
1. **Every step line MUST be numbered** -- including IF, ELSE, ENDIF, WHILE, ENDWHILE
2. **ON_FAIL is the ONLY unnumbered line** -- it attaches to the step above it
3. **Last block in the file is the entry point**
4. **INTENT is required** -- every block must declare why it exists
5. **SET_CALL before SET** -- `SET x = CALL block` is SET_CALL, not a regular SET
6. **Inputs via CLI**: `venv/Scripts/python.exe src/main.py file.ir key=value key2=value2`

### Example
```
BLOCK compound_interest
  INTENT: "calculate compound interest on a principal amount"

  INPUTS:
    principal: number
    rate: number
    years: number

  OUTPUT:
    total: number

  STEPS:
    1. SET multiplier = 1 + rate
    2. SET i = 0
    3. SET total = principal
    4. WHILE i < years DO
    5.   SET total = total * multiplier
    6.   SET i = i + 1
    7. ENDWHILE
    8. PRINT total
    9. RETURN total

  PROOF:
    - total IS number
    - total > principal
```

## Project Commands
- **Run**: `venv/Scripts/python.exe src/main.py <file.ir> [key=value ...]`
- **Validate**: `venv/Scripts/python.exe src/ir_validator.py <file.ir>`
- **Explain**: `venv/Scripts/python.exe src/ir_explainer.py <file.ir>`

## Project Structure
- `src/ir_parser.py` -- parses .ir files into structured blocks
- `src/ir_interpreter.py` -- executes blocks with tracing and proof verification
- `src/ir_validator.py` -- static analysis before execution
- `src/ir_explainer.py` -- translates IR back to natural language
- `src/llm_prompts.py` -- prompt templates for LLM generation
- `src/main.py` -- entry point
- `examples/` -- example .ir programs
- `examples/generated/` -- programs generated from natural language
- `docs/grammar.bnf` -- formal grammar specification
- `docs/language-design.md` -- language design document
- `progress.txt` -- project progress log
