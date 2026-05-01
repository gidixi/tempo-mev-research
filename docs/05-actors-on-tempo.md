# Actors on Tempo — Who's Doing What

> Map of the addresses that drive observable activity on Tempo's
> StablecoinDEX, Fee-AMM, and bridge stack. Some are infrastructure; most
> appear briefly and stop; one dominates.

This map is current as of 2026-05-01. The chain is early-stage; the cast
of characters is small.

## The protocol-team layer

| Address | Role | Evidence |
|---|---|---|
| `0x2932f071c699caa9d2a1b045face79668244a232` | Tempo deployer EOA | Same EOA deployed V4 PoolManager + UniversalRouter + bridge hook |
| `0x7169a78a59f136876e724b648fbb339a42f46888` | Bridge V4 hook | See [`reverse-engineering/ownership-evidence.md`](../reverse-engineering/ownership-evidence.md) |
| `0x33620f…` | V4 PoolManager | Standard Uniswap V4 PoolManager deployment by Tempo team |
| `0x1febb…` | UniversalRouter | Standard V4 UniversalRouter |
| `0xf958979d1d33df49d34fceecd147d78e1c60bd06` | Pool initializer | Initializes V4 pools; address watched in our scanner |

These collectively constitute Tempo's bridge stack. The bridge handles
~35-39% of CLOB taker volume by routing V4 swaps through `beforeSwap`
into the StablecoinDEX precompile.

## The dominant market maker

| Address | Role | Capital | Behavior |
|---|---|---:|---|
| `0x710f8c994064211f34469f71c483e1e0ab193f2e` | Sole observed CLOB MM | $75k–150k | Posts BID/ASK at ±10 ticks on USDC.e/pathUSD continuously, uses `placeFlip` for auto-rotation |

Properties:

- **Always quoted**: in every observation we made (including 1h passive
  recon on 2026-05-01), `0x710f` is at ±10. Some snapshots show liquidity
  at ±20, ±30, ±40, ±50 as well, suggesting they extend the grid in some
  market conditions.
- **High frozen capital**: orders posted are 10× larger than typical retail
  ($75k vs $200). Subsidized or bankrolled position.
- **Approximate revenue**: ~$8/day on the observed flow at 1bp spread.
  ~4% APR on $75k capital, far below market for a profit-driven MM.
- **Probably aligned with Tempo team**: high frozen capital + low APR +
  pegging-style behavior pattern matches "protocol peg-keeper" or
  "Tempo-funded MM service".

## The dominant taker

| Address | Role | Frequency | Pattern |
|---|---|---:|---|
| `0x7169…6888` | V4 hook (= bridge) | 84% of fills in 1h sample | Routes V4 swap through CLOB `beforeSwap`; takes whatever is at best price |
| `0xe59f2f6ace8b9f985900f14462fbaa40385ce441` | "Dominant taker" | ~10% | Persistent taker across all observations; identity unclear |

`0x7169` is by definition the same as the bridge hook above. The 84%
concentration is the headline number: Tempo's taker side is dominated by
bridge inbound flow.

`0xe59f` appears to be either:

- A second bridge / aggregator we haven't reverse-engineered yet, or
- A high-volume retail user (less likely given consistency over weeks), or
- A sister bot of the bridge hook (handles a separate use case).

We did not investigate `0xe59f` deeply because the behavior was consistent
with simple taker — submitting swap txs that hit best CLOB price.

## Secondary makers

| Address | Role | Capital | Behavior |
|---|---|---:|---|
| `0xc04ae144d8554c373f00c997fae3fbbb464d7414` | Secondary MM (deeper grid) | ~$400 observed | Posts at ±100, ±50, ±25 in some snapshots; rare fills |

`0xc04a` posts deeper-tick orders in a pattern resembling outer-ring
static-MM. In the 14.75h survey window, `0xc04a` had 6 placements observed
but **zero fills**. Either an experimental MM, a competitor that gave up,
or a slow-rotation strategy that we didn't observe long enough to see fill.

## Recurring takers (smaller volume)

| Address | Pattern |
|---|---|
| `0x39a296beeb7b99c7f32add70f64871f557ccce27` | "feeamm_arb operator" — name is our internal label, the EOA looks like an arb bot or active swapper |
| `0x76a21038…` | Burst pattern: multiple small fills within minutes |
| `0xa9d6fa8f…ddf9` | Occasional |
| `0x84ff332d…` | Single large fill observed |
| `0xf7deea32…` | New taker during D1 run |
| `0x2630c366…` | New taker during D1 run |

Total population of distinct takers in the 14.75h survey window: ~10-20.
Most of them appear once or twice and then are silent.

## Inactive but watched

| Address | Why we watch |
|---|---|
| `0xac66413A3973e40ddec4357EfF31AE3Db77483d1` | Our bot wallet (D1 trader). Cashed out 2026-04-30. |
| `0x4c68B8EbF15dC1cE85D30B7e08B5Eba20DB5acC4` | User MetaMask wallet — receives bridge-out funds |
| `0x1E04345578B7051A386FC4b82E760A3A093d0efF` | User Tempo Smart Account (Tempo Transaction envelope) |

These are present for completeness; not relevant for outsider MEV.

## Top makers/takers — observed concentration

From 1h fresh sample on 2026-05-01:

| Side | Top actor | Share |
|---|---|---:|
| Maker | `0x710f` | **100%** of fills |
| Taker | `0x7169` (V4 hook) | 84% |
| Taker | `0xe59f` | 10% |
| Taker | All others combined | 6% |

This is not "early-stage chain with diverse activity"; this is "two-actor
flow funnel with occasional retail noise". The chain has not yet reached
the volume / participant diversity that would make MEV / MM economics
robust for outsiders.

## How this matters for strategy

Anyone considering deploying capital on Tempo CLOB needs to understand:

1. **The `0x710f` slot is structurally defended** (subsidy patterns).
   Direct competition at the same tick is a structural loss.
2. **The `0x7169` flow is captive** to V4 routing. Outsider MMs at deeper
   ticks don't see this flow; the hook routes to best price (= `0x710f`)
   regardless of book depth.
3. **Outsider takers (`0xe59f` etc.) are rare and small**. The volume from
   non-bridge takers is sub-$1k/day at current observation. Not enough
   for a standalone MM.

Combined: an outsider MM on Tempo today is competing with subsidized infra
on a flow funnel that's owned by the protocol team. The right strategic
response is **not** "find a clever way to compete"; it's **wait for the
chain to grow until the flow diversifies**, at which point the math
changes.

This matches the conclusion in [`10-feasibility-synthesis.md`](10-feasibility-synthesis.md).

---

*Status: actor identities Verified by chain observation. Roles/labels are
Inferred from behavior pattern. Capital figures are Verified for `0x710f`
(via order amount in `OrderPlaced` events). Concentration percentages are
from 1h fresh sample on 2026-05-01 (n=90 fills); larger samples may shift
the numbers but are unlikely to change the pattern.*
