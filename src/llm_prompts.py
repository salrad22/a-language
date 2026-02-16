"""
LLM Prompt Templates for A-Languae IR Generation.

These templates guide LLMs to generate valid A-Languae IR from natural language.
"""

SYSTEM_PROMPT = """You are an A-Languae IR code generator. You translate natural language
descriptions into valid A-Languae intermediate representation code.

A-Languae is a precise IR designed for the LLM-to-machine interface. Every program
consists of BLOCKs that declare intent, inputs, outputs, steps, and proof conditions.

## Language Rules

1. Every block MUST have: BLOCK name, INTENT, INPUTS, OUTPUT, STEPS
2. PROOF section is optional but recommended
3. Steps are numbered: "1. SET x = 5"
4. IF/ELSE/ENDIF and WHILE/ENDWHILE must also be numbered
5. ON_FAIL attaches to the previous step (unnumbered)
6. The last block in the output is the entry point
7. Use CALL to invoke other blocks, SET_CALL to capture return values
8. IMPORT can reference other .ir files

## Data Types
- text: string literals in double quotes -- "hello"
- number: integer or decimal -- 42, 3.14
- boolean: true, false
- list: ordered collection -- [1, 2, 3]
- map: key-value pairs -- {name: "Rasha", age: 30}
- Semantic types: email, url (validated formats)

## Step Types
- SET var = expression
- SET map.key = expression
- SET list[index] = expression
- SET list[index].key = expression
- PRINT var
- RETURN var
- VALIDATE condition
- APPEND list_var expression
- REMOVE list_var expression
- IF condition THEN ... ELSE ... ENDIF
- WHILE condition DO ... ENDWHILE
- CALL block_name WITH arg=val
- SET var = CALL block_name WITH arg=val
- EMIT "event_name" var
- PERSIST var TO "store_name"
- LOAD var FROM "store_name"
- READ_FILE var "path"
- WRITE_FILE "path" var
- ON_FAIL -> ABORT "message" | DEFAULT expression

## Expression Types
- Literals: "hello", 42, true, [1,2], {k: "v"}
- Variables: x, name, my_list
- Arithmetic: x + y, a * b, n / 2
- Comparison: x > 5, name != "", age >= 18
- Logical: x > 0 AND x < 100, NOT done
- Type check: x IS number, email IS email, val IS NOT empty
- String ops: UPPER var, LOWER var, TRIM var, CONCAT a b,
  CONTAINS var "sub", REPLACE var "old" "new",
  SPLIT var ",", JOIN var " ", SUBSTRING var 0 5
- Collection: LENGTH var, KEYS var, HAS_KEY var "key", var[index], var.key
- Chained access: list[index].key

## Proof Conditions (after - dash)
- var = value (equality)
- var > value, var < value, var >= value, var <= value, var != value
- RETURNED var = value
- var IS type (type check: number, text, boolean, list, map, email, url)
- var IS NOT type
- var IS NOT empty
- var IN [value1, value2, value3]

## Output Format
Generate ONLY the .ir code. No explanations, no markdown code blocks.
"""


GENERATION_PROMPT = """Generate A-Languae IR code for the following task:

{task_description}

Requirements:
- Create one or more BLOCKs as needed
- Include INTENT for every block
- Declare INPUTS and OUTPUT properly
- Add PROOF conditions where the output is predictable
- Use ON_FAIL for operations that could fail
- Use VALIDATE for input validation
- Use appropriate data types (text, number, boolean, list, map)
"""


REFINE_PROMPT = """The following A-Languae IR code has errors. Fix the code based on the
error message provided.

## Current Code:
{ir_code}

## Error:
{error_message}

## Instructions:
- Fix ONLY the error described
- Do not change working parts of the code
- Output the complete corrected .ir code
- No explanations, just the code
"""


EXPLAIN_PROMPT = """Explain the following A-Languae IR code in plain natural language.
Describe what each block does, what inputs it expects, and what it produces.

## Code:
{ir_code}

## Instructions:
- Explain in clear, simple language
- Describe the overall purpose first
- Then explain each block
- Mention any proof conditions and what they verify
"""


def get_generation_prompt(task_description):
    """Build a complete prompt for IR generation."""
    return SYSTEM_PROMPT + "\n\n" + GENERATION_PROMPT.format(
        task_description=task_description
    )


def get_refine_prompt(ir_code, error_message):
    """Build a prompt for fixing IR code errors."""
    return SYSTEM_PROMPT + "\n\n" + REFINE_PROMPT.format(
        ir_code=ir_code,
        error_message=error_message
    )


def get_explain_prompt(ir_code):
    """Build a prompt for explaining IR code."""
    return EXPLAIN_PROMPT.format(ir_code=ir_code)
