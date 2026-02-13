# A-LANGUAE: Language Design Foundation

## 1. Vision

A-Languae is an intermediate representation (IR) language designed for the
LLM-to-machine interface. It sits between natural human language and machine
execution.

Current programming languages were designed for humans to type. They compromise
between human readability and machine precision, and do neither optimally.

A-Languae removes that compromise:
- Humans communicate intent in natural language to an LLM
- The LLM generates precise IR (this language)
- The IR executes on the machine with full traceability

```
Human -> (natural language) -> LLM -> (A-Languae IR) -> Interpreter -> Result
```

## 2. Core Principles

### 2.1 Intent is structural, not decorative
Every block declares WHY it exists. Intent is part of the language, not a
comment that drifts out of sync.

### 2.2 Failure is first-class
Every operation that can fail MUST declare what happens on failure. The language
rejects incomplete failure handling. No silent errors, no uncaught exceptions.

### 2.3 Proof over trust
Blocks declare verifiable conditions (PROOF section) that can be checked after
execution. The code proves it did what it claimed.

### 2.4 One way to say each thing
No syntactic sugar, no operator overloading, no clever shortcuts. One concept,
one expression. This makes LLM generation reliable and reduces ambiguity.

### 2.5 Verbose is fine
The LLM generates the IR, not a human typing. Token cost is cheap. Precision
is expensive when you don't have it. The language favors explicitness over
brevity.

### 2.6 Traceable execution
Every step is visible. Every decision has a record. When something goes wrong,
the full chain from intent to failure is inspectable.


## 3. Current State

### What exists (v0.4)
- Block structure: BLOCK, INTENT, INPUTS, OUTPUT, STEPS, PROOF
- Step types: SET, PRINT, RETURN
- Input handling: "none" only
- Data types: text (strings), number (integer and decimal)
- Expressions: literals, variable references, binary operations (+, -, *, /)
- Proof verification: RETURNED var = value, var = value, var > value, var < value
- Execution trace: full variable history displayed on proof failure
- Parser: src/ir_parser.py (with expression parser)
- Interpreter: src/ir_interpreter.py (with evaluator and trace debugger)
- Entry point: src/main.py

### Example programs
- examples/hello.ir -- hello world (text, proof)
- examples/arithmetic.ir -- math operations (numbers, arithmetic, multi-proof)
- examples/debug_demo.ir -- intentional proof failure (trace debugger demo)


## 4. Turing Completeness Checklist

The minimum requirements for a computationally complete language:

- [x] Variables (store and retrieve data)
- [x] Conditionals (IF / ELSE branching)
- [x] Loops or Recursion (WHILE loops)
- [x] Arbitrary data storage (lists)

Status: 4 of 4 complete. THE LANGUAGE IS TURING COMPLETE.


## 5. Language Specification

### 5.1 Program Structure

A program consists of one or more BLOCKs. Each block is a self-contained unit
of work.

```
BLOCK <name>
  INTENT: "<purpose>"
  INPUTS: none | <input list>
  OUTPUT:
    <name>: <type>
  STEPS:
    <numbered steps>
  PROOF:
    <verification conditions>
```

### 5.2 Sections

| Section | Required | Purpose |
|---------|----------|---------|
| BLOCK   | Yes      | Names the block |
| INTENT  | Yes      | Declares why this block exists |
| INPUTS  | Yes      | Declares what data the block needs |
| OUTPUT  | Yes      | Declares what the block produces |
| STEPS   | Yes      | The operations to perform, in order |
| PROOF   | No       | Conditions to verify after execution |

### 5.3 Data Types (current)

| Type | Description | Example |
|------|-------------|---------|
| text | String of characters | "Hello, World!" |
| number | Integer or decimal | 42, 3.14 |

### 5.3 Data Types (planned)

| Type | Description | Example |
|------|-------------|---------|
| text | String of characters | "Hello" |
| number | Integer or decimal | 42, 3.14 |
| boolean | True or false | true, false |
| list | Ordered collection | [1, 2, 3] |
| map | Key-value pairs | {name: "Rasha"} |
| email | Valid email address | (semantic type) |
| url | Valid URL | (semantic type) |

Semantic types (email, url, etc.) are types that carry validation and meaning
beyond their raw data. An email is not just a string -- it implies format rules,
validation, and domain-specific behavior.

### 5.4 Step Types (current)

| Step | Syntax | Description |
|------|--------|-------------|
| SET | SET var = expression | Assign a value (string, number, or binary operation) |
| PRINT | PRINT var | Output a variable to console |
| RETURN | RETURN var | Return a value from the block |

Expressions support: string literals ("hello"), number literals (42, 3.14),
variable references (x), and binary operations (a + b, x * 2).

### 5.4 Step Types (planned)

| Step | Syntax | Description |
|------|--------|-------------|
| SET | SET var = value | Assign a value |
| PRINT | PRINT var | Output to console |
| RETURN | RETURN var | Return from block |
| IF | IF condition THEN ... | Conditional branch |
| ELSE | ELSE ... | Alternative branch |
| WHILE | WHILE condition DO ... | Loop |
| CALL | CALL block_name WITH inputs | Call another block |
| VALIDATE | VALIDATE var AGAINST constraints | Check constraints |
| EMIT | EMIT event_name {data} | Emit an event |
| PERSIST | PERSIST var TO store | Save data |
| ON_FAIL | ON_FAIL -> action | Failure handler |

### 5.5 Proof Conditions (current)

| Condition | Syntax | Description |
|-----------|--------|-------------|
| Return check | RETURNED var = value | Verify return value (string or number) |
| Equality | var = value | Verify variable equals value |
| Greater than | var > value | Verify variable greater than value |
| Less than | var < value | Verify variable less than value |

On proof failure, the interpreter displays a full execution TRACE showing
every step and every variable's state at each point.

### 5.5 Proof Levels

PROOF is optional. When absent, the block is "unverified" — valid but flagged.
When present, proofs can operate at different levels of certainty:

**Level 1: Exact** — known output, full verification
```
PROOF:
  - RETURNED result = 120
```

**Level 2: Type** — unknown value, known shape
```
PROOF:
  - RETURNED result IS number
  - name IS text
  - active IS boolean
```

**Level 3: Constraint** — unknown value, known bounds
```
PROOF:
  - tax > 0
  - tax < price
  - score >= 0
  - score <= 100
```

**Level 4: Membership** — value must be one of a set
```
PROOF:
  - grade IN ["A", "B", "C", "F"]
  - status IN ["active", "inactive", "pending"]
```

**Level 5: Relationship** — values relate to each other
```
PROOF:
  - output <= input
  - total = subtotal + tax
```

**Level 6: Existence** — value is present and non-empty
```
PROOF:
  - RETURNED response IS NOT empty
```

### 5.5 Proof Conditions (current)

| Condition | Syntax | Status |
|-----------|--------|--------|
| Return check | RETURNED var = value | Implemented |
| Equality | var = value | Implemented |
| Greater than | var > value | Implemented |
| Less than | var < value | Implemented |
| Greater/equal | var >= value | Implemented |
| Less/equal | var <= value | Implemented |
| Not equal | var != value | Implemented |
| Type check | var IS type | Implemented |
| Membership | var IN [values] | Implemented |
| Emptiness | var IS NOT empty | Implemented |
| Relationship | var = expr | Planned |


## 6. Feature Roadmap

### Phase 1: Core Language (Turing Complete)
Priority: Make the language capable of expressing any computation.

1. ~~Number type and arithmetic (SET x = 5, SET y = x + 3)~~ DONE
2. ~~Boolean type and comparisons (SET flag = x > 5)~~ DONE
3. ~~Conditionals (IF / ELSE / ENDIF)~~ DONE
4. ~~Loops (WHILE / ENDWHILE)~~ DONE
5. ~~Lists (literals, index access, APPEND, LENGTH)~~ DONE
6. ~~Multi-block programs (CALL with arguments, return values)~~ DONE

PHASE 1 COMPLETE.

### Phase 2: Intent and Safety
Priority: The features that make this language unique.

7. ~~ON_FAIL failure handling (ABORT + DEFAULT strategies)~~ DONE
8. ~~VALIDATE with constraints~~ DONE
9. ~~Semantic types (email, url validation in VALIDATE and PROOF)~~ DONE
10. ~~Expanded PROOF conditions (IS type, IN membership, IS NOT empty)~~ DONE
11. ~~Input handling with constraints (CLI args, type validation)~~ DONE

PHASE 2 COMPLETE.

### Phase 3: Real-World Capability
Priority: Make the language useful for actual tasks.

12. ~~Maps / key-value structures ({key: value}, dot access, KEYS, HAS_KEY)~~ DONE
13. ~~String operations (UPPER, LOWER, TRIM, CONCAT, CONTAINS, REPLACE, SPLIT, JOIN, SUBSTRING)~~ DONE
14. ~~File I/O (READ_FILE, WRITE_FILE)~~ DONE
15. ~~EMIT events (structured event logging)~~ DONE
16. ~~PERSIST data (JSON-based persistence with PERSIST/LOAD)~~ DONE
17. ~~Module system (IMPORT directive, cross-file CALL)~~ DONE

PHASE 3 COMPLETE.

### Phase 4: LLM Integration
Priority: Close the loop -- LLM generates IR from natural language.

18. ~~Formal grammar specification (BNF) -- docs/grammar.bnf~~ DONE
19. ~~LLM prompt templates for IR generation -- src/llm_prompts.py~~ DONE
20. ~~Validation tool (static analysis before execution) -- src/ir_validator.py~~ DONE
21. ~~IR-to-natural-language explainer (reverse direction) -- src/ir_explainer.py~~ DONE

PHASE 4 COMPLETE. ALL FOUR PHASES DONE.


## 7. Architectural Decisions

### 7.1 Scoping: BLOCK is the universal unit
A BLOCK is a function, a class, a module boundary -- all in one concept.
No need for separate function/class/method keywords. BLOCKs call BLOCKs.
Modules come later as files containing multiple BLOCKs.

### 7.2 Debugging: Trace on failure
The interpreter records every variable at every step. On proof failure,
the full trace is displayed automatically. No breakpoints, no step-through,
no print-statement guessing. The trace IS the debugger.

### 7.3 Interop: Own interpreter now, transpiler later
- Now: own Python interpreter (full control over tracing, proofs, error messages)
- Later: transpiler to Python/JS for production use
- Long term: compile to WASM for universal execution
We keep the interpreter because it IS the product -- tracing and proof
verification live here.

### 7.4 Versioning: VERSION header + LLM re-generation
- Each .ir file will carry a VERSION declaration
- Changes are additive where possible (new features don't break old syntax)
- When breaking changes happen, the LLM re-generates from original intent
- Unique advantage: intent doesn't change, only representation does

## 8. Design Decisions Log

| Date | Decision | Reasoning |
|------|----------|-----------|
| 2026-02-13 | Python for interpreter | Fast iteration, language design is priority over performance |
| 2026-02-13 | Interpreter over compiler | Language will change frequently, need fast feedback |
| 2026-02-13 | IR over declarative | Declarative hides decisions, IR keeps chain traceable |
| 2026-02-13 | INTENT as required section | Core differentiator: code must declare why it exists |
| 2026-02-13 | PROOF as language concept | Verification built in, not bolted on as tests |
| 2026-02-13 | BLOCK as universal unit | No separate function/class/method -- simplifies the language |
| 2026-02-13 | Trace debugger | Auto-display execution history on proof failure |
| 2026-02-13 | Own interpreter first | Full control over unique features (tracing, proofs) |
| 2026-02-13 | VERSION in files | Future-proofing with LLM re-generation as migration path |
| 2026-02-13 | Numbers + arithmetic | First expansion: expressions, binary ops, numeric proofs |
| 2026-02-14 | ON_FAIL per-step attachment | More precise than try/catch blocks -- each step owns its failure |
| 2026-02-14 | ABORT shows cause chain | Custom message + underlying error, full diagnostic path |
| 2026-02-14 | VALIDATE as standalone step | Guard/assertion independent from SET, checks conditions inline |
| 2026-02-14 | Semantic types via regex | email/url validated by pattern matching in check_type() |
| 2026-02-14 | CLI input with type checking | Inputs validated against INPUTS declaration at entry |
| 2026-02-14 | Maps as Python dicts | Simple internal representation, {key: value} syntax |
| 2026-02-14 | Keyword-style string ops | UPPER var not var.upper() -- consistent with language style |
| 2026-02-14 | Events as structured log | EMIT collects events displayed in [EVENTS] section |
| 2026-02-14 | JSON persistence | PERSIST/LOAD use .store/ directory with JSON files |
| 2026-02-14 | IMPORT with relative paths | Modules resolved relative to importing file |
| 2026-02-14 | Static validator | Catches undefined vars, missing blocks before execution |
| 2026-02-14 | Explainer for reverse direction | IR -> natural language closes the Human->LLM->IR->Human loop |
