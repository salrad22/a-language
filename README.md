# A-Languae

An intermediate representation (IR) language designed for the LLM-to-machine interface.

## The Thesis

```
Human (natural language) -> LLM -> IR (.ir code) -> Machine (interpreter)
```

Programming languages were designed for humans to type. A-Languae is designed for LLMs to generate -- optimized for precision, intent capture, and verifiability. Every program carries its own purpose (INTENT), safety contracts (ON_FAIL), and correctness proofs (PROOF).

## Quick Example

```
BLOCK greet
  INTENT: "greet the user by name"

  INPUTS:
    name: text

  OUTPUT:
    greeting: text

  STEPS:
    1. SET greeting = CONCAT "Hello, " name
    2. PRINT greeting
    3. RETURN greeting

  PROOF:
    - greeting IS text
    - greeting IS NOT empty
```

## Getting Started

### Prerequisites
- Python 3.8+

### Setup
```bash
python -m venv venv
source venv/bin/activate   # Linux/Mac
# or: venv\Scripts\activate  # Windows
```

### Run a program
```bash
python src/main.py examples/hello.ir
```

### Run with inputs
```bash
python src/main.py examples/inputs.ir name="Rasha" age=30
```

### Validate before running
```bash
python src/ir_validator.py examples/hello.ir
```

### Explain a program in natural language
```bash
python src/ir_explainer.py examples/hello.ir
```

## Language Features

- **Variables and arithmetic**: SET, binary operators (+, -, *, /)
- **Control flow**: IF/ELSE/ENDIF, WHILE/ENDWHILE
- **Data types**: text, number, boolean, list, map
- **Semantic types**: email, url (validated formats)
- **Multi-block programs**: CALL, SET_CALL, IMPORT
- **List operations**: APPEND, REMOVE, index access, SET list[i], SET list[i].key
- **Map operations**: dot access, SET map.key, KEYS, HAS_KEY
- **String operations**: UPPER, LOWER, TRIM, CONCAT, CONTAINS, REPLACE, SPLIT, JOIN, SUBSTRING
- **Safety**: ON_FAIL (ABORT/DEFAULT), VALIDATE assertions
- **I/O**: PRINT, READ_FILE, WRITE_FILE, EMIT events, PERSIST/LOAD
- **Verification**: PROOF section with type checks, equality, range, membership
- **Traceability**: full execution trace on proof failure

See [docs/language-design.md](docs/language-design.md) for the full language design document and [docs/grammar.bnf](docs/grammar.bnf) for the formal grammar.

## Project Structure

```
src/
  ir_parser.py        # Parses .ir files into structured blocks
  ir_interpreter.py   # Executes blocks with tracing and proof verification
  ir_validator.py     # Static analysis before execution
  ir_explainer.py     # Translates IR back to natural language
  llm_prompts.py      # Prompt templates for LLM generation
  main.py             # Entry point

examples/             # Example .ir programs (18 programs)
examples/generated/   # Programs generated from natural language

docs/
  grammar.bnf         # Formal BNF grammar specification
  language-design.md  # Language design document
```

## How LLMs Use This

The project includes a `CLAUDE.md` file that teaches any Claude Code agent the full A-Languae syntax. When a user describes a task in natural language, the agent:

1. Generates a `.ir` file
2. Validates it (static analysis)
3. Executes it (with proof verification)
4. Explains it back in natural language (if needed)

No API keys. No extra dependencies. The conversation is the pipeline.

## License

TBD
