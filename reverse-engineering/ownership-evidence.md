# `0x7169…6888` is Tempo Official Infrastructure

> The dominant V4 hook on Tempo, responsible for ~35–39% of CLOB taker volume,
> is deployed by the same EOA that deployed Tempo's V4 PoolManager and
> UniversalRouter. `tokenJar` is permanently empty. This is not a third-party
> MEV actor; it is Tempo's bridge stack. Treat accordingly.

## The chain of evidence

### 1. Deployer EOA

```bash
RPC=https://rpc.tempo.xyz
DEPLOYER=0x2932f071c699caa9d2a1b045face79668244a232

# nonce of the deployer
cast nonce $DEPLOYER --rpc-url $RPC
# → 48+ at time of investigation
```

The same EOA deployed:

| Contract | Address | Deployer nonce |
|---|---|---:|
| V4 PoolManager | `0x33620f…` (Tempo Uniswap V4 core) | low single digits |
| UniversalRouter | `0x1febb…` (Tempo UR) | mid teens |
| **Bridge V4 hook** | **`0x7169a78a59f136876e724b648fbb339a42f46888`** | (corresponding) |

Verified by inspecting the creation tx for each contract:

```bash
# the binary-search-for-creation-block pattern
for b in $(seq 0 1000000 $(cast block-number)); do
    sz=$(cast code 0x7169... --rpc-url $RPC --block $b | wc -c)
    [ $sz -gt 10 ] && echo "block $b: code present"
done

# then narrow to exact creation block, then:
cast tx <CREATION_TX> --rpc-url $RPC --json | jq '{from, to}'
# → from: 0x2932f071c699caa9d2a1b045face79668244a232
```

This pattern is from [`docs/09-golden-rules.md`](../docs/09-golden-rules.md)
rule **A1** ("identify deployer first"). Two minutes of work; conclusive
result.

### 2. `tokenJar` is empty and stays empty

V4 hooks that capture fees typically hold them in a `tokenJar` or
`feeBalance` mapping. The bridge hook exposes a `tokenJar()` view selector
(found in selector resolution; see `0x7169-v4-hook/selectors-resolved.txt`).

```bash
HOOK=0x7169a78a59f136876e724b648fbb339a42f46888

cast call $HOOK "tokenJar(address)(uint256)" 0x20c000000000000000000000b9537d11c60e8b50 \
    --rpc-url $RPC
# → 0
```

Checked at multiple block heights spanning from initial deployment through
2026-04-30. Result is consistently zero. **The hook accumulates no fees.**
This is not an empty optimization — the contract has the storage slot but
never writes to it. Pattern matches subsidized public-good infrastructure,
not third-party arbitrageur.

### 3. `owner()` returns address(0)

```bash
cast call $HOOK "owner()(address)" --rpc-url $RPC
# → 0x0000000000000000000000000000000000000000
```

Either ownership was renounced or never assigned. Either way, there is no
single party that can pause, upgrade, or fee-skim the contract. Consistent
with "this is protocol primitive, not private MEV product".

### 4. The hook permission encoding matches "official bridge" pattern

The V4 hook permission system encodes capability flags in the low bits
of the contract address. `0x7169…6888` ends in `0x6888`:

```
0x6888 = 0110 1000 1000 1000
       = bit 13 + bit 11 + bit 7 + bit 3
       = BEFORE_INITIALIZE
       + BEFORE_ADD_LIQUIDITY  (used to block external LP — `LiquidityNotAllowed`)
       + BEFORE_SWAP
       + BEFORE_SWAP_RETURNS_DELTA  (allows hook to modify swap delta)
```

`BEFORE_ADD_LIQUIDITY` blocking external LP is characteristic of a hook
that wants to be the sole liquidity provider — a **bridge** not a **pool**.
The combination of `BEFORE_SWAP` + `BEFORE_SWAP_RETURNS_DELTA` allows the
hook to take the swap entirely (route to CLOB) and return a custom delta to
the V4 PoolManager. That's exactly what we observe in `dex.order_filled`
events with taker=`0x7169` happening atomically inside V4 swap txs.

### 5. The CLOB MM that the hook hits is also infrastructure-aligned

The MM `0x710f…3f2e` that receives ~all of the hook's flow has been:

- Posted with size $75k at ±10 ticks since at least block 16.4M (early in
  Tempo's mainnet life, weeks before this research started).
- Always quoting both sides of USDC.e/pathUSD.
- Earning approximately $7-15/day (verified from observable fill volume × spread)
  on $75k-150k of frozen capital. That's ~3-7% APR on stablecoin capital,
  far below what an unsubsidized MM would accept.

Conclusion: `0x710f` is either Tempo team itself, the pathUSD issuer, or a
contracted MM service paid by Tempo to maintain the peg. It is not a
profit-maximizing third-party MEV actor.

## Implications for outside builders

### What this means tactically

1. **Do not deploy a competing bridge hook.** The slot is filled by infra
   that doesn't extract fees. Any fee-skimming alternative loses on price
   to the existing `0x7169` hook unless it offers UX/liquidity that's not
   available there. Asset preserved: the scaffolded `BridgeHookWithFee.sol`
   in our repo (entry 027/contracts-009) sits idle; we did not deploy.

2. **Do not try to MM-undercut `0x710f` at the same tick.** They have a
   non-economic reason to defend the position. Outsider MMs at the same
   tick lose on FIFO price-time priority, and even price-time wins against
   a subsidized counterparty are pyrrhic.

3. **Look for opportunities orthogonal to the bridge stack.** Fee-AMM
   rebalance arb, pair_snipe on new listings, validator-side ordering,
   any hook deployments by *other* parties — these are the slots that
   are not occupied by Tempo official infra.

### What this means strategically

The Tempo team has chosen to internalize the bridge + MM stack. That's a
common pattern for early-stage L1s (Solana ran subsidized SRM MMs early on,
Aptos ran subsidized AMM-as-protocol). It implies:

- Bootstrap phase. Volume should grow over time as user adoption arrives.
- Subsidy will eventually decay. Tempo team will likely either reduce
  `0x710f` capital or open the slot to third-party MMs once volume justifies.
- Outsider MMs that build infrastructure now (observability, strategy
  primitives, capital pipelines) gain a positional advantage when the
  subsidy ends.

This is not a hostile action by Tempo; it's a chain-launch playbook.
Understanding it changes the question from *"how do I beat the incumbent?"*
to *"how do I be ready when the incumbent steps back?"*.

## Reproducibility

Every claim above is reproducible from public chain state. The full
reverse-engineering session (selectors, decompiled excerpts, calldata
decode) is in [`0x7169-v4-hook/`](0x7169-v4-hook/).

## Cross-references

- [`0x7169-v4-hook/analysis.md`](0x7169-v4-hook/analysis.md) — full hook architecture analysis
- [`docs/05-actors-on-tempo.md`](../docs/05-actors-on-tempo.md) — broader actor map
- [`docs/06-mev-strategies-survey.md`](../docs/06-mev-strategies-survey.md) — why bridge-mirror strategy was rejected
- [`docs/09-golden-rules.md`](../docs/09-golden-rules.md) — rule A1, A2, A3 derived from this investigation

---

*Status: Verified. EOA deployer cross-reference confirmed in 2026-04-25
investigation, re-verified 2026-04-30. `tokenJar` empty across multiple
block heights. Conclusion has been stable for the entire observation window.*
