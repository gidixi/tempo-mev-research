# Golden Rules — what we learned the hard way

> 24 rules distilled from 4 weeks of building strategy on Tempo mainnet.
> Each rule has a real incident behind it; cost in capital or wasted hours
> is annotated where measurable. None of these are hypothetical.

The rules are organized by category. Rules marked **G\*** (Generic) apply to
any chain MEV/MM work; rules marked **T\*** (Tempo-specific) apply because
of Tempo's particular architecture.

---

## A — Discovery & due diligence

### A1. Identify the deployer of every contract before competing with it [G]

**Cost**: 2 minutes (one `cast tx` + one `cast call`).
**Saving**: weeks of wasted development.

```bash
# Step 1: find creation block (binary search on code size)
for b in $(seq 0 1000000 $(cast block-number)); do
    sz=$(cast code <ADDRESS> --rpc-url $RPC --block $b | wc -c)
    [ $sz -gt 10 ] && echo "block $b: code present, narrow further"
done

# Step 2: inspect creation tx
cast tx <CREATION_TX> --rpc-url $RPC --json | jq '{from, to}'

# Step 3: deployer profile
cast nonce <DEPLOYER> --rpc-url $RPC
# high nonce + EOA + zero token balance = operator pattern
```

Real incident: we spent days scaffolding `BridgeHookWithFee.sol` (25 tests
green, ready to deploy) before running this check on the competitor hook
`0x7169`. The check took 2 minutes and showed Tempo official infra. Asset
preserved, not deployed; weeks of work converted from "almost shipped" to
"ready when subsidy ends".

### A2. The triple "protocol-owned" pattern [G]

When you see **two of these three** traits on a contract, high probability
it's protocol infrastructure, not third-party MEV:

1. `owner()` returns `address(0)` (renounced or never set).
2. Fee accumulator (`tokenJar`, `feeBalance`, etc.) **permanently empty** at
   multiple block heights.
3. **Same EOA deployer** as other core protocol contracts.

Don't compete on pricing with protocol-owned contracts. They have a
non-economic reason to defend.

### A3. Observed volume ≠ catchable volume [G]

Volume on-chain is *visibility*, not *accessibility*. If the flow is
captive to a default routing layer (a wallet's "send" button, a bridge
aggregator's quoter, an L1's official UI), you can't capture it even by
offering a strictly better price. The user/bot doesn't know you exist.

Before sizing an opportunity:
- "Is this flow routed by default through someone else's UI?"
- "Who controls the wallet/aggregator that generates this flow?"
- "What's the cost of redirecting that flow to my implementation?"

Often that last cost is "buy your way into the wallet's quoter list", which
is impossible for an outsider builder.

### A4. One `cast tx` reveals almost everything [G]

From a single creation-tx hash you derive:

- **Deployer** (`from`)
- **Method** (`to == 0x4e59...956c` → CREATE2 canonical;
  `to == null` → Tempo Transaction envelope; `to == 0x...` → factory)
- **Block number** → cross-reference with other deploys in the same period
- **Gas spent** → bytecode size approximation, complexity heuristic

`cast tx` is the first query for any unknown contract.

---

## B — Reverse engineering & dataset hygiene

### B1. Reverse engineering pays even if you don't deploy [G]

The Heimdall + selector-resolution pass on `0x7169` and `0x1febb` (~3 days
of work) yielded **three precompile bindings** not in any public ABI:
`quoteSwapExactAmountIn`, `swapExactAmountIn`, `withdraw`. These are reusable
infrastructure for any future strategy on Tempo, regardless of whether the
specific strategy that motivated the reverse pays off.

Tools:

- `cast code <addr>` — bytecode dump
- Custom Python `extract_selectors.py` — function selectors from bytecode
- `cast 4byte <selector>` — 4byte directory lookup
- `heimdall decompile --include-sol` — Solidity-ish output
- `heimdall disassemble` — assembly view

**Invest in knowledge before product.** Knowledge doesn't decay; product can
be obsolete in weeks.

### B2. Deduplicate logs before estimating market size [G]

Our `tuning.jsonl` had a **4.5× duplicate factor** from WebSocket reconnect
events re-emitting the same `OrderFilled` log with different `ts_ms`. Every
market metric for two weeks was inflated 4.5×, leading to multiple wrong
"this is profitable" decisions.

Before estimating any market:

```bash
# distinct log entries
jq -c 'select(.kind=="X") | "\(.fields.block)|\(.fields.id)"' log.jsonl \
  | sort -u | wc -l

# vs raw count
grep -c '"kind":"X"' log.jsonl
```

If the ratio exceeds 1.5, deduplicate first.

### B3. Foundry fork doesn't run chain-specific precompiles [T]

EVM-modified precompiles have no bytecode at the standard EVM level. `vm.fork`
+ `eth_getCode` returns empty/inconsistent → call reverts.

For integration tests on Tempo precompiles, use **live cast smoke scripts**
instead of Foundry fork. Pattern: read recent on-chain state, simulate the
strategy's decisions, compare against actual outcome.

### B4. "Successful test" does not imply "matches reality" [G]

Tests that compare strategy output to strategy logic are circular. They
verify "the code does what the code says", not "the code matches the chain".

Always pin at least one regression test against an externally-validated
ground-truth value: a known-good `cast call` result, a recorded production
trade, a chain-emitted event payload.

### B5. Theoretical analysis ≠ current revenue [G] **★**

> Estimated potential = upper bound, not catchable today. If the gap between
> theoretical estimate and observed activity exceeds 100×, the chain is
> early-stage and the edge is not catchable.

**Wait + monitor; do not build.**

Real example: `docs/mev-analysis/03-fee-amm-analysis.md` projected
$500-50k/event for Fee-AMM rebalance arb. Observation: $0.0024/swap. Gap:
200,000×. The strategy was correctly rejected by this rule alone; subsequent
analysis confirmed the verdict.

This rule is the most important in the document. Every other rule is local
optimization; B5 is the global filter.

---

## C — Build hygiene

### C1. CREATE2 init-code-hash is fragile [G]

Don't add interface methods or compiler flags after deployment if the
init-code-hash matters (vanity address, deterministic deploy). Use external
side-interfaces (`IFooView`, `IFooMutating`) for composition; keep the main
contract immutable to its CREATE2 salt.

### C2. Prefer `via_ir` for complex contracts [G]

Tempo's StablecoinDEX precompile takes complex calldata (PoolKey, SwapParams).
Solidity stack depth is shallower than via_ir. If your tests fail with
"stack too deep", switch to `via_ir = true` in foundry.toml before
refactoring.

### C3. Slither clean ≠ audited [G]

Slither static analysis catches the obvious. Real audits catch business
logic and economic vulnerabilities. Don't market "Slither clean" as
"audited"; users notice the difference and rightly distrust.

### C4. Side-interfaces isolate ABI extension from core ABI [G]

Use `IFooView`, `IFooMutating` separately. Extending the core `Foo`
interface forces re-deployment if the contract is immutable; side-interfaces
let you add bindings to a new caller without touching the original
init-code.

### C5. Pin version everywhere [G]

`package.json`, `Cargo.toml`, `foundry.toml`, `requirements.txt` — pin every
dependency. Auto-updates have introduced silent breaks (changed default
options, deprecated function signatures, ABI mismatches) repeatedly.

---

## D — Vanity address mining

### D1. Vanity address mining for V4 hooks is trivial on CPU [G]

`cast create2 -j 16` on an 8-core mid-range CPU finds a hook address with
the right permission bits in 25ms median. Don't gate scaffolding work on
"need GPU mining"; just run `cast create2`.

### D2. Hook permission bits are encoded in low bits of address [T → V4]

```
ends in 0x6888 = bit 13 + 11 + 7 + 3
                = BEFORE_INITIALIZE + BEFORE_ADD_LIQUIDITY
                + BEFORE_SWAP + BEFORE_SWAP_RETURNS_DELTA
```

Always decode these bits when investigating a V4 hook; the permission
combination tells you what the hook *can* do.

---

## E — Operations

### E1. Stack safety is for liveness, not for profit [G]

We invested 4 days in safety stack work (entries 075, 080, 082, 083 in the
private log) before D1 launch. That investment paid off: 4 incidents during
testing, 0 capital lost. **But** the stack didn't help economically — the
bot was technically perfect and economically zero. Safety and economics are
independent gates; both must pass.

### E2. Manual recovery procedure must be validated pre-launch [G]

Before going live, run the recovery procedure on a paper-trade order
(cancel + withdraw). Don't rely on a not-yet-tested `recover-orders.sh`
script. Our script had an auth-decryption bug that surfaced the moment we
needed it most. The fallback was four hand-typed `cast send` commands
copy-pasted from the script's docstring. Validate the script before
trusting it.

### E3. Engine validation ≠ economic validation [G] **★**

A bot that does what we coded ≠ a bot that makes money. The D1 run had
12 fills (engine works), 0 realized profit (economics broken). Naming the
two gates explicitly avoids the trap of celebrating engine successes as if
they were economic wins.

### E4. The bot is the termometer, not the thermostat [G]

When the strategy is in early-discovery phase, the bot's *primary*
deliverable is data, not P&L. Run it scanner-only when the deliverable is
"do we understand the market?"; switch to capital-deployed only when
"we understand the market and the answer is yes, deploy".

This is rule **E1** generalized: economics and infrastructure-quality are
separate things; treat them separately.

---

## F — Strategy & decision

### F1. Investigate before optimizing [G]

We had a known issue (FIFO loss vs incumbent at ±10) and spent a week
optimizing the strategy code (075-083 architectural fixes, math
calibration, killswitch wiring) — all of which was correct work but didn't
address the actual bottleneck (incumbent presence at the operating tick).
The right first action would have been recon to confirm whether ±100 had
fills (it didn't); we instead fixed everything except the wrong thing.

### F2. Cancel ≠ failure; cancel = knowledge gained [G]

When a strategy is rejected by analysis (B5, A2, A3), that's a successful
investigation, not a failed bet. The week of work that produces the rejection
is more valuable than the year of work that produces the wrong-strategy
deployment.

### F3. The price-time queue is not a competitive lever for retail capital [T]

`0x710f` has $75k posted at ±10. To FIFO-priority them at the same tick
requires being there *first*. Anyone with $75k who's there before you wins
on time. Anyone with less can't displace them on price (same tick = same
price). **Retail-sized FIFO competition at occupied ticks is a structural
loss.**

### F4. Don't deploy production strategies in scanner-mode infrastructure [G]

We left `STRATEGY_ENABLED=true SIMULATE=false WALLET_PRIVKEY_ENV=…` in the
default `.env`. Anyone running `scripts/start.sh` would have deployed live
trades. We added a separate `recon-start.sh` that explicitly disables
strategy + wallet for the recon phase. **Modes that risk capital should
require explicit opt-in.**

---

## G — Math & numbers

### G1. Pin externally-verified numerics in tests [G] **★**

Tests must include at least one regression that compares strategy output to
**externally observed reality** (not formula self-consistency). For our
PRICE_SCALE bug, the test that would have caught it would have been:

```rust
#[test]
fn flip_grid_escrow_matches_chain() {
    // For tick=-10, $100 amount, escrow on chain = $99.99
    // (verified by cast call quoteSwapExactAmountIn)
    let escrow = compute_escrow(amount=100_000_000, tick=-10);
    assert_eq!(escrow, 99_990_000);  // hardcoded from chain
}
```

If we'd had this test, the 10× math error would have been caught at the
first refactor. Without it, the bug survived 161 tests.

### G2. Round-trip math through chain semantics, not human intuition [T]

Tempo's `tick = 0.1bp` is unusual. Don't assume your mental model. Write
the math as:

```
price(tick) = (PRICE_SCALE + tick) / PRICE_SCALE
amount_out_of_bid_fill = amount_in × price(tick) / 1
escrow_at_bid_post = amount × price(tick) / 1  // for BID
escrow_at_ask_post = amount                     // for ASK (in input token)
```

And document the source-of-truth per chain; don't reuse Uniswap V3 mental
models on Tempo.

### G3. PnL telemetry must reconcile with chain state per fill [G]

Periodically (every N fills, or every checkpoint) compare the bot's
internal "expected balance" to the chain's `getInternalBalance`. Drift > $0
indicates a bug. Our pre-fix code had drift of ~10% per cycle that nobody
noticed because the drift was deterministic (always the same direction).

### G4. Slippage and edge are not the same metric [G]

`slippage` = price impact of a single trade vs mid-market.
`edge` = profit captured in a strategy round-trip.

Conflating them in variable names (`edge_bps` for what is actually `tick
distance`) is the kind of name-bias that hides bugs. Be pedantic with
naming.

---

## H — When to stop

### H1. If you see the same pattern recurring, the system is telling you something [G]

Three D-1-style failures (075, 080, 086) all rooted in "we shipped before
we understood the constraints". The third one cost real capital plus the
math discovery. The system was telling us: build slower, validate empirically.

When a pattern recurs, the rule isn't "we need a better fix for *this*
incident"; the rule is "we've been ignoring *the system's signal*".

### H2. Strategy that requires whitelist permission is not a strategy [G]

Validator-side ordering MEV is the most powerful position on Tempo, but
it requires being a validator, which today requires explicit team
allocation that is not yet open to outsiders. **Don't plan a strategy
whose viability depends on permission you can't grant yourself.**

If the permission becomes available later, great — that becomes a new
opportunity to evaluate at that time. But don't make it the primary plan.

### H3. The honest answer "the chain isn't ready yet" is a valid plan output [G] **★**

Hold + monitor + redirect attention is a legitimate output of strategic
analysis. It doesn't mean the analysis failed; it means the analysis
succeeded in identifying that this is the wrong moment. The cost of
patience is opportunity cost (other chains, other products); the cost of
forcing it is real capital + months of effort.

---

*Each rule above traces back to at least one incident in the
`tempo-nexora-bot` private log. The starred (★) rules — B5, E3, G1, H3 —
are the ones whose violation cost the most. If you remember nothing else
from this document, remember those four.*
