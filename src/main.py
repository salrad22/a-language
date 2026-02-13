import sys
from ir_parser import parse, parse_program
from ir_interpreter import execute, format_value


def parse_input_value(text):
    """Parse a command-line input value into the appropriate type."""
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
    # String (strip quotes if present)
    if text.startswith('"') and text.endswith('"'):
        return text[1:-1]
    return text


def main():
    if len(sys.argv) < 2:
        print("Usage: python main.py <file.ir> [key=value ...]")
        sys.exit(1)

    filepath = sys.argv[1]

    # Parse command-line inputs (key=value pairs after the filename)
    cli_inputs = {}
    for arg in sys.argv[2:]:
        if '=' in arg:
            key, value = arg.split('=', 1)
            cli_inputs[key.strip()] = parse_input_value(value.strip())
        else:
            print(f"Warning: Ignoring invalid input '{arg}' (expected key=value)")

    try:
        with open(filepath, 'r') as f:
            source = f.read()
    except FileNotFoundError:
        print(f"Error: File '{filepath}' not found")
        sys.exit(1)

    # Parse all blocks in the file (with import resolution)
    import os
    base_path = os.path.dirname(os.path.abspath(filepath))
    try:
        blocks, block_order = parse_program(source, base_path=base_path)
    except SyntaxError as e:
        print(f"Parse error: {e}")
        sys.exit(1)

    # The last block in the file is the entry point
    entry_name = block_order[-1]
    entry_block = blocks[entry_name]

    # Execute with inputs
    try:
        result, proof_passed = execute(entry_block, all_blocks=blocks, inputs=cli_inputs)
    except RuntimeError as e:
        print(f"Runtime error: {e}")
        sys.exit(1)

    # Summary
    print("---")
    display = format_value(result) if result is not None else "None"
    if proof_passed:
        print(f"[RESULT] {display}")
    else:
        print(f"[RESULT] {display} (PROOF FAILED)")
        sys.exit(1)


if __name__ == '__main__':
    main()
