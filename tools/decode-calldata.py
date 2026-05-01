#!/usr/bin/env python3
"""Decode UniversalRouter execute(bytes,bytes[],uint256) calldata."""
import sys

UR_COMMANDS = {
    0x00: "V3_SWAP_EXACT_IN", 0x01: "V3_SWAP_EXACT_OUT", 0x02: "PERMIT2_TRANSFER_FROM",
    0x03: "PERMIT2_PERMIT_BATCH", 0x04: "SWEEP", 0x05: "TRANSFER", 0x06: "PAY_PORTION",
    0x08: "V2_SWAP_EXACT_IN", 0x09: "V2_SWAP_EXACT_OUT", 0x0a: "PERMIT2_PERMIT",
    0x0b: "WRAP_ETH", 0x0c: "UNWRAP_WETH", 0x0d: "PERMIT2_TRANSFER_FROM_BATCH",
    0x0e: "BALANCE_CHECK_ERC20",
    0x10: "V4_SWAP", 0x11: "V3_POSITION_MANAGER_PERMIT", 0x12: "V3_POSITION_MANAGER_CALL",
    0x13: "V4_INITIALIZE_POOL", 0x14: "V4_POSITION_MANAGER_CALL",
    0x21: "EXECUTE_SUB_PLAN",
}

V4_ACTIONS = {
    0x00: "INCREASE_LIQUIDITY", 0x01: "DECREASE_LIQUIDITY", 0x02: "MINT_POSITION",
    0x03: "BURN_POSITION", 0x04: "SWAP_EXACT_IN_SINGLE", 0x05: "SWAP_EXACT_IN",
    0x06: "SWAP_EXACT_OUT_SINGLE", 0x07: "SWAP_EXACT_OUT", 0x08: "DONATE",
    0x09: "SETTLE", 0x0a: "SETTLE_ALL", 0x0b: "SETTLE_PAIR", 0x0c: "TAKE",
    0x0d: "TAKE_ALL", 0x0e: "TAKE_PORTION", 0x0f: "TAKE_PAIR", 0x10: "CLOSE_CURRENCY",
    0x11: "CLEAR_OR_TAKE", 0x12: "SWEEP", 0x13: "WRAP", 0x14: "UNWRAP",
}

raw = sys.argv[1]
if raw.startswith("0x"): raw = raw[2:]
data = bytes.fromhex(raw)

assert data[:4] == bytes.fromhex("3593564c"), "expected execute(bytes,bytes[],uint256)"
body = data[4:]

def word(off): return int.from_bytes(body[off:off+32], "big")

cmd_off = word(0x00)
inp_off = word(0x20)
deadline = word(0x40)
print(f"deadline = {deadline}")

cmd_len = word(cmd_off)
cmd_bytes = body[cmd_off+32 : cmd_off+32+cmd_len]
print(f"\ntop-level commands ({cmd_len} bytes): {cmd_bytes.hex()}")
for c in cmd_bytes:
    print(f"  0x{c:02x} = {UR_COMMANDS.get(c, '?UNKNOWN')}")

inp_count = word(inp_off)
print(f"\ninputs[] count = {inp_count}")

for i in range(inp_count):
    rel_off = word(inp_off + 32 + 32*i)
    abs_off = inp_off + 32 + rel_off
    in_len = word(abs_off)
    in_bytes = body[abs_off+32 : abs_off+32+in_len]
    print(f"\n--- input[{i}] len={in_len} ---")

    cmd = cmd_bytes[i]
    if cmd == 0x10:  # V4_SWAP
        # input is bytes that itself contains (bytes actions, bytes[] params)
        sub = in_bytes
        actions_off = int.from_bytes(sub[0:32], "big")
        params_off = int.from_bytes(sub[32:64], "big")
        actions_len = int.from_bytes(sub[actions_off:actions_off+32], "big")
        actions = sub[actions_off+32 : actions_off+32+actions_len]
        print(f"  V4 actions ({actions_len}b): {actions.hex()}")
        for a in actions:
            print(f"    0x{a:02x} = {V4_ACTIONS.get(a, '?')}")

        params_count = int.from_bytes(sub[params_off:params_off+32], "big")
        print(f"  V4 params count = {params_count}")
        for j in range(params_count):
            p_rel = int.from_bytes(sub[params_off + 32 + 32*j : params_off + 64 + 32*j], "big")
            p_abs = params_off + 32 + p_rel
            p_len = int.from_bytes(sub[p_abs:p_abs+32], "big")
            p_bytes = sub[p_abs+32 : p_abs+32+p_len]
            act = actions[j]
            print(f"    action[{j}] {V4_ACTIONS.get(act,'?')} len={p_len}")
            print(f"      raw: {p_bytes.hex()}")
            if act == 0x06:  # SWAP_EXACT_OUT_SINGLE
                # (PoolKey, zeroForOne, amountOut, amountInMaximum, hookData)
                # PoolKey = (Currency c0, Currency c1, uint24 fee, int24 tickSpacing, IHooks hooks) = 5 slots
                if p_len >= 5*32:
                    c0 = "0x" + p_bytes[12:32].hex()
                    c1 = "0x" + p_bytes[44:64].hex()
                    fee = int.from_bytes(p_bytes[64:96], "big")
                    spacing = int.from_bytes(p_bytes[96:128], "big", signed=True) if p_bytes[96] < 0x80 else int.from_bytes(p_bytes[96:128], "big") - 2**256
                    hooks = "0x" + p_bytes[140:160].hex()
                    z4o = bool(int.from_bytes(p_bytes[160:192], "big"))
                    a_out = int.from_bytes(p_bytes[192:224], "big")
                    a_in_max = int.from_bytes(p_bytes[224:256], "big")
                    print(f"      PoolKey: c0={c0} c1={c1} fee={fee} tickSpacing={spacing} hooks={hooks}")
                    print(f"      zeroForOne={z4o} amountOut={a_out} amountInMax={a_in_max}")
