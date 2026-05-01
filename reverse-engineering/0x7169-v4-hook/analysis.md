# Bridge V4 Hook `0x7169` — Architecture Analysis

> Reverse engineering of the dominant V4 hook on Tempo. Covers selector
> map, hook architecture, and the `beforeSwap` → CLOB routing pattern that
> handles ~35-39% of taker volume.

For ownership / "who deployed this" evidence see
[`../ownership-evidence.md`](../ownership-evidence.md).

## Vital stats

- **Address**: `0x7169a78a59f136876e724b648fbb339a42f46888`
- **Bytecode size**: ~28.9 KB (raw hex; ~14.5 KB compiled)
- **Selectors found**: 19 (14 resolved via 4byte, 5 unresolved as of 2026-04-25)
- **Hook permissions** (from address low bits `0x6888`):
  - BEFORE_INITIALIZE
  - BEFORE_ADD_LIQUIDITY (used to block external LP — `LiquidityNotAllowed`)
  - BEFORE_SWAP
  - BEFORE_SWAP_RETURNS_DELTA (modifies swap delta)
- **Owner**: `address(0)` (renounced or never set)
- **`tokenJar`**: permanently empty across all observed block heights

## Selector map

Full selector list in [`selectors-resolved.txt`](selectors-resolved.txt).
Highlights:

| Selector | Resolved | Role |
|---|---|---|
| `0x575e24b4` | `beforeSwap(address,(address,address,uint24,int24,address),(bool,int256,uint160),bytes)` | Main entry point — V4 calls this before swap, hook routes to CLOB |
| `0xb47b2fb1` | `afterSwap(address,(...),(...),int256,bytes)` | Settlement post-swap |
| `0x259982e5` | `beforeAddLiquidity(...)` | Reverts with `LiquidityNotAllowed` — block external LP |
| `0x21d0ee70` | `beforeRemoveLiquidity(...)` | Reverts with `LiquidityNotAllowed` |
| `0x6fe7e6eb` | `afterInitialize(...)` | Pool init callback |
| `0x490c98f5` | `tokenJar()` | View — fee accumulator (always 0 in observation) |
| `0xc4e833ce` | `getHookPermissions()` | View — permission flags |
| `0xdc4c90d3` | `poolManager()` | View — V4 PoolManager address |

Five selectors remain unresolved by the 4byte directory at the time of
investigation: `0x2d910fb4`, `0x3f7d1179`, `0x3ffd12f6`, `0x5c128225`,
`0xcd272714`, `0xf777ce22`. They likely correspond to internal helpers or
hook-specific custom errors not registered with 4byte.

## Architecture (inferred from beforeSwap calldata + decompile)

```
EOA trader / aggregator
      │
      │ submit V4 swap tx
      ▼
UniversalRouter 0x1febb…
      │
      │ execute V4_SWAP action
      ▼
V4 PoolManager 0x33620f…
      │
      │ beforeSwap callback (atomic)
      ▼
HOOK 0x7169a78a…6888
      │
      │ internal call to StablecoinDEX
      ▼
StablecoinDEX 0xdec0…0000
      │
      │ swapExactAmountIn  (or quoteSwapExactAmountIn during preview)
      ▼
match against best CLOB price → fills MM (e.g. 0x710f)
      │
      │ OrderFilled event emitted
      │ delta returned to PoolManager
      │
      ▼
afterSwap callback finalizes
      │
      ▼
EOA trader receives output token
```

The whole flow happens in a single transaction. There is no mempool
visibility window between V4 swap submission and CLOB matching; the hook
makes the routing decision atomically.

## What this means for outsider MEV strategies

### What's structurally impossible

- **Mempool front-running of bridge swaps**. The CLOB hit is atomic with
  the V4 tx. By the time you see the V4 tx in mempool (assuming Tempo
  even gives mempool visibility), the CLOB match is already determined
  by `beforeSwap`. There's no delay window to insert your own tx.

- **Backrunning the bridge swap to capture imbalance**. The swap fully
  settles in the same tx; you see it in `afterSwap` events but the
  state change is already complete.

### What's still possible

- **Be at best price when `beforeSwap` evaluates**. Hook routes to
  whatever the CLOB shows as best at execution time. If you have an
  order at a price strictly better than the incumbent's, the hook routes
  to you. (This is what produced our 1 fill from `0x7169` during D1 at
  block 17,366,504, when our `BID @0` was at the mid and the
  incumbent's BID was at -10.)

- **Be at the same tick with time-priority**. If the incumbent is
  exhausted at a tick (rare, given $75k size), your order at the same
  tick fills next — *if* you posted before any other competitor at that
  tick. In practice we observed zero such windows.

### What's not currently relevant

- Competing fee-skim hooks. Building `BridgeHookWithFee.sol` (which we
  did, internal) is a viable contract design but has no path to taker
  flow without owning a piece of Tempo's wallet/aggregator stack.

## What the hook does NOT do

A few capabilities common in V4 hooks that this one doesn't have:

- **No internal liquidity pool**. The hook doesn't store its own
  reserves; it routes 100% to CLOB.
- **No fee accumulator**. `tokenJar` exists but is never written to.
- **No custom tick mapping**. CLOB uses its own tick math; the hook just
  passes through.
- **No oracle integration**. Routing decisions are based on CLOB state
  alone.
- **No conditional routing**. Always routes (no "use internal LP if
  better" logic).

This is consistent with "official infrastructure focused on bridge
flow", not "complex MEV-extracting hook".

## Reproducibility recipe

To re-run the reverse-engineering yourself:

```bash
RPC=https://rpc.tempo.xyz
HOOK=0x7169a78a59f136876e724b648fbb339a42f46888

# 1. Get bytecode
cast code $HOOK --rpc-url $RPC > bytecode.hex

# 2. Extract selectors
python3 ../tools/extract-selectors.py < bytecode.hex > selectors.txt

# 3. Resolve via 4byte
while read sig; do
    cast 4byte "$sig"
done < selectors.txt

# 4. Decompile (requires heimdall: cargo install heimdall)
heimdall decompile --include-sol $HOOK --rpc-url $RPC

# 5. Verify ownership
DEPLOYER=0x2932f071c699caa9d2a1b045face79668244a232
cast nonce $DEPLOYER --rpc-url $RPC

# 6. Verify tokenJar empty
cast call $HOOK "tokenJar(address)(uint256)" \
    0x20c000000000000000000000b9537d11c60e8b50 \
    --rpc-url $RPC
# expect: 0
```

## Files in this folder

- [`bytecode.hex`](bytecode.hex) — raw EVM bytecode (28.9 KB)
- [`selectors-raw.txt`](selectors-raw.txt) — extracted selectors before resolution
- [`selectors-resolved.txt`](selectors-resolved.txt) — selectors with 4byte resolutions
- [`decompiled-excerpt.sol`](decompiled-excerpt.sol) — Heimdall decompile, first 100 lines
  (full ~26 KB decompile not included — easily regenerated locally)

The decompile excerpt is provided for orientation; the full decompiled
Solidity is not committed because it's regeneratable in 30s with
`heimdall decompile` and storing 26 KB of decompiled output adds noise to
the repo. The resolved selectors are usually enough for understanding.

---

*Status: hook permissions, selector list, and architecture flow are
Verified. The 5 unresolved selectors are Inferred to be internal
helpers/custom errors based on absence from 4byte and observed calldata
patterns. The "what's structurally impossible" claims are Verified by
direct attempt during D1.*
