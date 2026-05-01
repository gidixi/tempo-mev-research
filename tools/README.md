# Tools

Three small, dependency-free utilities for analyzing Tempo on-chain data.
All Python 3.11+ stdlib only — no `pip install` step.

## `recon-report.py`

The main JSONL analyzer. Consumes the standard tuning log emitted by the
`tempo-nexora-bot` scanner (or any compatible producer) and outputs a 7-section
markdown report covering:

1. Window — duration, block range, record count
2. Fill-rate per tick depth — bucketed by |tick| from mid
3. MM presence map — top makers per tick bucket
4. Taker mix per tick depth — top takers per bucket
5. Orderbook current state — best bid/ask + per-tick liquidity
6. PairCreated signal — new pair listings
7. Decision gate — G1 PASS / G2 FAIL / G3 ANOMALY with explicit cutoffs

**Usage**:

```bash
python3 tools/recon-report.py --jsonl logs/tuning.jsonl
python3 tools/recon-report.py --jsonl logs/tuning.jsonl --output report.md
python3 tools/recon-report.py --jsonl logs/tuning.jsonl \
    --since 2026-05-01T00:00:00Z --until 2026-05-02T00:00:00Z
python3 tools/recon-report.py --pair USDT0  # default: USDC.e/pathUSD
```

A 1k-event sample log is included in [`../data/tuning-sample.jsonl`](../data/)
so the tool can be exercised end-to-end without spinning up a bot.

**Output decision gate cutoffs** (configurable in source):

```python
DECISION_TARGET_FILLS_PER_DAY = 0.5      # G1 PASS threshold for ±100-199 bucket
DECISION_MAX_MAKERS_PASS = 2              # max distinct makers @±100 for PASS
DECISION_MAX_MAKERS_FAIL = 4              # min distinct makers @±100 for FAIL
```

These reflect "is this MM tick range viable for outsider capital?".
Reasonable, not authoritative — a Tempo team reading might want different
cutoffs.

## `extract-selectors.py`

Bytecode → function selector list. Walks an EVM bytecode hex string,
identifies `PUSH4` immediately followed by an `EQ` (the classic
selector-dispatch pattern) and emits unique 4-byte selectors.

**Usage**:

```bash
# from a hex file
python3 tools/extract-selectors.py < reverse-engineering/0x7169-v4-hook/bytecode.hex

# resolve to function signatures via 4byte directory
python3 tools/extract-selectors.py < bytecode.hex \
    | xargs -I {} cast 4byte {}
```

Lightweight; doesn't catch all selector patterns (e.g. binary-search
dispatch as used in optimizer-aggressive contracts), but covers the
common case for hand-written or moderately-optimized contracts.

## `decode-calldata.py`

Decode `execute()` calldata for Uniswap UniversalRouter or similar
multi-action routers. Extracts the action stream and parameters for human
reading.

**Usage**:

```bash
python3 tools/decode-calldata.py 0x3593564c000...  # execute(bytes,bytes[],uint256)
```

Specific to the V4 UniversalRouter pattern; useful for decoding the
calldata of bridge txs to understand what V4 actions are being requested
before they hit the hook.

## A note on the bot's daemon scripts

The Bash scripts that orchestrate the bot's lifecycle (`start.sh`,
`stop.sh`, `status.sh`, `tail.sh`, etc.) live in the private
`tempo-nexora-bot` repo, not here. They drive a binary that's specific to
that codebase. The tools in this folder are the bits that anyone can
use independent of that binary — they consume the standard
`tuning.jsonl` schema and produce reports.

If you'd like to spin up an equivalent Tempo scanner, the relevant
event subscriptions are documented in [`../docs/01-architecture-from-outside.md`](../docs/01-architecture-from-outside.md);
any Reth-compatible client + WS subscription on the precompile addresses
will reproduce the JSONL.
