import sys
from ir_parser import parse, parse_program
from ir_interpreter import execute


def main():
    if len(sys.argv) < 2:
        print("Usage: python main.py <file.ir>")
        sys.exit(1)

    filepath = sys.argv[1]

    try:
        with open(filepath, 'r') as f:
            source = f.read()
    except FileNotFoundError:
        print(f"Error: File '{filepath}' not found")
        sys.exit(1)

    # Parse all blocks in the file
    try:
        blocks, block_order = parse_program(source)
    except SyntaxError as e:
        print(f"Parse error: {e}")
        sys.exit(1)

    # The last block in the file is the entry point
    entry_name = block_order[-1]
    entry_block = blocks[entry_name]

    # Execute
    try:
        result, proof_passed = execute(entry_block, all_blocks=blocks)
    except RuntimeError as e:
        print(f"Runtime error: {e}")
        sys.exit(1)

    # Summary
    print("---")
    if proof_passed:
        print(f"[RESULT] {result}")
    else:
        print(f"[RESULT] {result} (PROOF FAILED)")
        sys.exit(1)


if __name__ == '__main__':
    main()
