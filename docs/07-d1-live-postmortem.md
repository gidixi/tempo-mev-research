# D1 Live Post-Mortem — flip_grid mainnet, 2026-04-29

> 12 fills. $0 realized. 4-week build, 3.5h live, 1 hidden bug discovered the
> hard way, full capital recovered. This is what happened, in order.

## Setup

- **Pair**: USDC.e/pathUSD on Tempo StablecoinDEX (`0xdec0…0000`)
- **Capital**: $200 split — $100 pathUSD + $100 USDC.e + $1.27 gas reserve
- **Bot wallet**: `0xac66413A3973e40ddec4357EfF31AE3Db77483d1` (EOA, not a Tempo Transaction smart account)
- **Strategy**: `flip_grid` using the precompile's native `placeFlip(amount, is_bid, tick, flip_tick)` semantic
- **Configuration**: `tick=0` initial post (= price 1.0000 exactly), `flip_tick=±10` for auto-rotation
- **Pre-launch validation**: 4 prior incidents debugged across entries 075, 080, 082, 083 (architectural fixes, unit fix, balance cache race, multi-agent audit batch). Stack judged "stable for ≥30 minutes without intervention".

## Run timeline (block 17,358,593 → 17,387,255)

```
17358593  BID 0x4c5 @0 + ASK 0x4c4 @0 placed (cycle 1 open)
17358690  ASK 0x4c4 partial fill $4.94 by 0x2630c366  (new taker)
17359085  ASK 0x4c4 partial fill $6.00 by 0xe59f      (predicted)
17359554  BID 0x4c5 partial fill $1.43 by 0x39a2      (feeamm_arb operator)
17360169  ASK 0x4c4 FULL FILL $89.06 by 0xe59f
          → atomic auto-flip → BID 0x4c6 @-10 escrow $99.99 pathUSD

17361260  BID 0x4c5 partial fill $0.49 by 0xf7deea32  (new taker)
17362343  BID 0x4c5 partial fill $88.78 by 0xe59f
17363704  BID 0x4c5 partial fill $1.41 by 0x39a2
17363795-914  BID 0x4c5 3 partials × $1.00 by 0x76a21038 (new, burst)
17366504  BID 0x4c5 partial fill $1.35 by 0x7169      ← V4 hook!
17366527  BID 0x4c5 FULL FILL $3.54 by 0x84ff332d
          → atomic auto-flip → ASK 0x4c7 @+10 escrow $100 USDC.e

17366527 → 17387255  ZERO fills. Both 0x4c6 and 0x4c7 stuck for ~1h.

[bot stop, manual recovery]
17386990  cancel 0x4c6 → escrow $99.99 pathUSD back to DEX internal
17387069  cancel 0x4c7 → escrow $100   USDC.e   back to DEX internal
17387255  withdraw $100 USDC.e → wallet ✓
17387XXX  withdraw $99.99 pathUSD (had to use 99,990,000 micro, NOT 100M) ← the bug surfaced
```

## What we expected vs. what happened

| Expected | Reality |
|---|---|
| ~10 fills/h baseline | 12 fills in 3.5h, but… |
| $0.10 per round-trip at tick=±10 | $0.01 per round-trip (10× lower) |
| Auto-flip cycles continue indefinitely | Cycle 1 closed; cycle 2 frozen at ±10 |
| FIFO competition manageable | 100% FIFO loss vs incumbent at ±10 |
| 24h projected $0.40-0.80 daily | Actual $0 realized, -$0.11 in gas |

## Why every fill at tick=0 produced exactly $0

`tick = 0` means `price = (PRICE_SCALE + 0) / PRICE_SCALE = 1.0000` exactly.

A fill at price 1.0000 is a pure inventory swap: $89.06 USDC.e becomes $89.06
pathUSD. No spread captured. No profit. The 12 fills at tick=0 looked like
healthy market activity (and the engine validation pass at entry 085 was
correct — the engine *did* work) but they crystallized zero P&L. The bot was
effectively a free swap service.

The auto-flip after each full fill was supposed to fix this: `BID @0` filled
→ rotate to `BID @-10`, where the 1bp spread becomes profit on the next fill.
That's where the second failure lived.

## Why the cycle-2 orders never filled

After the first auto-flip the bot held:
- `BID @-10`, $100 escrow pathUSD (order id `0x4c6`)
- `ASK @+10`, $100 escrow USDC.e (order id `0x4c7`)

Both at exactly the ticks where the dominant on-chain MM (`0x710f…3f2e`) sits
with **$75,000 of grid liquidity**. Tempo's StablecoinDEX uses strict
price-time FIFO matching at each tick level. `0x710f`'s orders were posted
months earlier; ours were posted minutes earlier. Every swap that wanted to
hit `±10` filled `0x710f` first and never reached us.

In 1h of post-flip waiting, our $200 sat behind $75k of older liquidity at
the same price. Probability of fill within reasonable bot lifetime:
~1/375 per fill event, when `0x710f` happens to be exhausted at the level.
We observed zero such events.

## The bug we didn't know we had until withdraw failed

After cancelling `0x4c6` (the BID @-10 with $100 nominal), the DEX precompile
returned the escrow to internal balance. We attempted:

```bash
cast send 0xdec0... "withdraw(address,uint128)" \
    0x20C0000000000000000000000000000000000000 100000000 \
    --rpc-url $RPC --keystore $KS
```

This **failed**. The precompile reverted because the actual escrow balance was
**99,990,000 micro pathUSD**, not 100,000,000.

Why? The precompile holds `amount × price` in escrow when a BID is placed:
- `price(tick=-10) = (PRICE_SCALE - 10) / PRICE_SCALE = 99,990 / 100,000 = 0.9999`
- escrow = `100,000,000 × 0.9999 = 99,990,000 micro pathUSD`

Our strategy code was computing expected profit as
`amount × |tick| / 10_000`. That formula assumes `tick = 1bp directly`, which
is what Uniswap V3 and Curve use. **Tempo uses `PRICE_SCALE = 100,000`**, so
`tick = 0.1bp`. The strategy code was overstating profit by 10× and
mis-sizing escrow expectations by the same factor. Min-profit thresholds,
killswitch loss thresholds, and PnL projections were all calibrated against
this wrong scale, which is why no internal alarm fired during 14 hours of
paper trading and 3.5 hours of live trading.

Detail: [`08-price-scale-math-bug.md`](08-price-scale-math-bug.md).

## Capital flow ledger (final)

| Asset | Pre-launch | Post-recovery | Δ |
|---|---:|---:|---:|
| Wallet pathUSD | $101.32 | $101.21 | -$0.11 |
| Wallet USDC.e | $100.04 | $100.04 | $0.00 |
| Total | **$201.36** | **$201.25** | **-$0.11** |

The $0.11 delta is purely gas. Capital integrity held through 4 incidents
(28/04 burst-revert, 29/04 unit-mismatch, 29/04 cycle-to-cycle race, 29/04
D1 live fail) plus manual recovery. **The safety stack worked. The economics
did not.**

## Five things this run actually proved

1. **The `placeFlip` precompile semantic works as documented.** Auto-flip is
   atomic with the fill (single tx). Order id is replaced with a new id at
   the flip tick, escrow is rolled into the new direction. No race between
   "fill" and "flip" exists at the protocol level. `0x4c4 → 0x4c6` and
   `0x4c5 → 0x4c7` confirmed this on-chain.

2. **The V4 hook routes to the CLOB at best price, not to the incumbent.**
   At block 17,366,504, taker `0x7169` (the V4 hook) hit our `BID @0` for
   $1.35, with `0x710f` posted at ±10 ($75k+). The hook chose the better
   price even though our size was tiny. Pre-launch audit was pessimistic
   about hook routing; real behavior is friendlier to outsider MMs at strict
   price-time priority.

3. **`0x710f` is unbeatable at price-time priority with retail capital.**
   FIFO at the same tick is a function of who arrived first. With $75k
   posted "forever" at ±10, an outsider MM with $200 will lose every match
   at that tick.

4. **Zero-bp fills are useless.** A fill at `tick=0` is a free swap, not a
   trade. Configuring the initial post at 0 and relying on auto-flip to rotate
   to ±N looks reasonable on paper — until you observe that the 0-tick fills
   produce the order-id rotation but not the spread capture.

5. **Test suites can lock in the wrong math indefinitely.** The 10× error
   was self-consistent (formula, threshold, killswitch, simulator all in the
   same wrong scale), so unit tests passed. The error surfaced only when
   external chain state (`withdraw` failed, escrow balance number) contradicted
   the internal model. Lesson distilled in
   [`09-golden-rules.md`](09-golden-rules.md), rule **G1**.

## What this run did not test

- Fill-rate at deeper ticks (±25, ±50, ±100, ±200). The bot only operated at
  tick=0 and ±10. The post-mortem fix (entry 087) configured `offset=100`
  but was committed and never deployed; capital was bridged out the next day.
- Concurrent multi-pair MM. Single-pair only.
- 2D-nonce / Tempo Transaction envelope for parallel order submission. The
  bot uses a sequential-nonce EOA.
- Fee-AMM rebalance arb under non-trivial TVL. At the time of the run,
  Fee-AMM TVL on USDC.e was $1.45 in total — too small to test.

The recon tool in [`tools/recon-report.py`](../tools/recon-report.py) was
built afterwards specifically to answer the deeper-tick question without
deploying capital again.

## What we'd do differently

1. **Validate price-scale empirically before committing capital**. One
   `cast call quoteSwapExactAmountIn` with a known-non-zero tick would have
   surfaced the 10× bug pre-launch, in 30 seconds, for $0.
2. **Refuse to launch at tick=0**. A configured tick of 0 means the cycle's
   first leg is guaranteed to be a free swap. Initial tick should be at the
   profit tick, not the rotation tick.
3. **Pre-flight a deeper tick (±50, ±100) in scanner-only mode** to confirm
   *any* fills happen there before posting capital.
4. **Stop confusing engine validation with economic validation.** Entry 085
   declared "D1 SUCCESS" based on technical milestones (fills happening,
   auto-flip atomic, hook routing observed). All correct. None of which
   imply the strategy makes money. New rule:
   *engine validation = "the bot does what we coded"*;
   *economic validation = "the bot makes money in production"*.
   They are independent gates.

## Cross-references

- `08-price-scale-math-bug.md` — anatomy of the 10× error and the fix
- `06-mev-strategies-survey.md` — why flip-grid was the right thing to test
  even though it failed
- `09-golden-rules.md` — rules G1, G3, G7 derive directly from this run
- `tools/recon-report.py` — the scanner-mode tool built post-mortem to
  empirically validate deeper-tick viability

---

*Status: all timeline events Verified on Tempo mainnet (chain id 4217). Block
range and capital figures reproducible from on-chain state. The internal
"why" sections are Inferred from bot logs; the bot logs themselves are
internal but the events they reference (`OrderPlaced`, `OrderFilled`,
`OrderCancelled`) are public on-chain and can be reproduced with
`cast logs`.*
