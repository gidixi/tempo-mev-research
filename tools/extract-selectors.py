#!/usr/bin/env python3
"""Extract function selectors from EVM bytecode.

Heuristic: Solidity dispatcher emits sequence:
    PUSH4 <selector>  (0x63 + 4 bytes)
    EQ                (0x14)
    PUSH2 <jumpdest>  (0x61 + 2 bytes)
    JUMPI             (0x57)

Vyper variant uses PUSH4 + XOR (0x18) + ISZERO (0x15) + PUSH2 + JUMPI.
"""
import sys, re, json

if len(sys.argv) < 2:
    print("usage: extract_selectors.py <bytecode.hex>")
    sys.exit(1)

raw = open(sys.argv[1]).read().strip()
if raw.startswith('"'): raw = raw.strip('"')
if raw.startswith("0x"): raw = raw[2:]
code = bytes.fromhex(raw)

selectors = set()

# Pattern A: PUSH4 ... EQ
for i in range(len(code) - 5):
    if code[i] == 0x63 and code[i+5] == 0x14:
        sel = code[i+1:i+5].hex()
        selectors.add(sel)

# Pattern B: DUP1 PUSH4 ... EQ (most common Solidity dispatcher)
for i in range(len(code) - 6):
    if code[i] == 0x80 and code[i+1] == 0x63 and code[i+6] == 0x14:
        sel = code[i+2:i+6].hex()
        selectors.add(sel)

# Pattern C: PUSH4 ... XOR / SUB (Vyper-like)
for i in range(len(code) - 5):
    if code[i] == 0x63 and code[i+5] in (0x18, 0x03):
        sel = code[i+1:i+5].hex()
        selectors.add(sel)

# Filter obvious noise: selectors that look like 0x00000000 or all-same
filtered = sorted(s for s in selectors if s != "00000000" and len(set(s)) > 1)
for s in filtered:
    print(s)
print(f"# total={len(filtered)}", file=sys.stderr)
