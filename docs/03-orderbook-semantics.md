# StablecoinDEX Orderbook — Semantics

> Tick math, FIFO matching, place-flip atomicity, escrow accounting. The
> non-obvious bits that surprised us in the field.

## Tick semantics

```
PRICE_SCALE = 100_000
price(tick) = (PRICE_SCALE + tick) / PRICE_SCALE
```

| tick | price | bp from mid |
|---:|---:|---:|
| 0 | 1.00000 | 0 |
| 1 | 1.00001 | 0.1 |
| 10 | 1.00010 | 1 |
| 100 | 1.00100 | 10 |
| 1000 | 1.01000 | 100 |
| 2000 | 1.02000 | 200 (max) |
| -100 | 0.99900 | -10 |
| -2000 | 0.98000 | -200 (min) |

**One tick = 0.1 bp**, *not* 1 bp as in Uniswap V3 / Curve / most CLOB
mental models. This is the source of one of the worst bugs we shipped
(see [`08-price-scale-math-bug.md`](08-price-scale-math-bug.md)).

Tick spacing constraint: tick must be a multiple of `TICK_SPACING` (= 10
in current implementation). Sub-spacing ticks are rejected; minimum
practical spread is 1bp (= 10 ticks each side from mid = 2bp roundtrip).

## Matching algorithm — strict price-time FIFO

The matching algorithm in `tempo/crates/precompiles/src/stablecoin_dex/`
is **strict price-time FIFO at each tick level**:

1. Best price (highest BID for an incoming sell, lowest ASK for an
   incoming buy) is matched first.
2. At each tick level, orders are stored in a doubly-linked list
   (`level.head` → `level.tail`). New orders are appended to `tail`.
3. Matches consume from `head`. When an order is fully consumed, the next
   order in the list moves up.

There is **no priority field** on orders: no maker rebate, no lane bonus,
no gas-price tiebreaker. The only inputs to matching priority are:

1. Tick (price). Better price wins.
2. Insertion order at the same tick. Older wins.

Practical implication: if an incumbent MM has $75k posted at tick X *and
got there first*, all incoming swaps that hit tick X fill the incumbent
until they're depleted, before reaching anyone else at the same tick.
There is no way for a smaller, later-posted order to displace.

This is the reason for our D1 economic failure (see
[`07-d1-live-postmortem.md`](07-d1-live-postmortem.md)) and the structural
verdict on FIFO competition (`docs/09-golden-rules.md` rule F3).

## Order data model

From `tempo/crates/precompiles/src/stablecoin_dex/order.rs`:

```rust
struct Order {
    order_id: u128,        // monotonic sequence per pair
    maker: Address,
    book_key: PairKey,     // keccak256 of (base, quote)
    is_bid: bool,
    tick: i32,
    amount: u128,          // original size (micro)
    remaining: u128,       // unfilled (micro)
    prev: OrderRef,        // doubly-linked list pointer
    next: OrderRef,
    is_flip: bool,         // is this a place-flip order?
    flip_tick: i32,        // tick to rotate to on full fill
}
```

What's *not* present: priority field, maker tier, lane assignment, fill
time tracking, expiry. The model is intentionally minimal.

## `placeFlip` semantics

The `placeFlip(amount, is_bid, tick, flip_tick)` selector creates an
auto-rotating order. On a full fill, the precompile **atomically** (within
the same tx that triggered the fill):

1. Marks the original order id as gone.
2. Creates a new order at `flip_tick` with the inverse `is_bid` flag.
3. Rolls the escrowed proceeds into the new order's escrow.

```
BID 0x4c4 @ tick=0 (escrow $100 USDC.e) — fully filled
   ↓ (same tx)
ASK 0x4c6 @ tick=-10 (escrow $100 pathUSD as inventory)
```

Wait, the example above looks wrong. Let me re-check:

```
ASK 0x4c4 @ tick=0 (escrow $100 USDC.e) — sells USDC.e for pathUSD
   ↓ filled at price 1.0000 → bot now holds $100 pathUSD in DEX internal
   ↓ atomic flip
BID 0x4c6 @ tick=-10 (escrow $99.99 pathUSD) — buys USDC.e at price 0.9999
```

The atomic-flip mechanic is what makes flip_grid attractive in theory:
single user tx upfront, perpetual liquidity rotation.

What it doesn't help with: actual fills happening at the rotated tick.
If the rotated tick has FIFO competition (incumbent at the same tick), the
auto-flipped order sits idle. We documented this in detail in
`07-d1-live-postmortem.md`.

## Escrow accounting (and the gotcha)

When an order is placed, the precompile escrows tokens from the maker's
internal balance:

| Order side | Escrow token | Escrow amount |
|---|---|---|
| BID @ tick t | quote token (e.g. pathUSD for USDC.e/pathUSD pair) | `amount × price(t)` |
| ASK @ tick t | base token (e.g. USDC.e) | `amount` (no price scaling) |

The non-obvious case is **BID escrow at non-zero tick**. For tick = -10:

```
escrow = 100_000_000 micro × (100_000 - 10) / 100_000
       = 100_000_000 × 99_990 / 100_000
       = 99_990_000 micro pathUSD
       = $99.99
```

A strategy expecting `escrow = amount × abs(tick) × bp_per_tick` (the
"natural" formula assuming `tick = 1bp`) would compute `escrow = $99.90`
or `$99.00` depending on the bp-per-tick assumption. None of those match
the real `$99.99`. **Mismatched escrow is what surfaces this bug**, both
in our case (withdraw failure) and any future case (over-collateralized
or under-collateralized order placement).

Cross-reference: [`08-price-scale-math-bug.md`](08-price-scale-math-bug.md).

## Cancel semantics

```
cancel(order_id) → escrow returned to maker's internal balance
```

Cancel is instant (single-tx, no time-priority loss for re-placement at
a different tick). However:

- Re-placing at the **same tick** puts the new order at the *tail* of
  that tick's queue — no time-priority preserved. This is why
  cancel-and-replace at the same tick to "refresh" doesn't help against
  FIFO incumbents.
- Cancel-and-replace at a *different* tick is the right pattern for
  re-pricing. The new tick's queue is fresh.

There is no atomic `modify` operation (cancel + place in one tx). For
that you'd need a Tempo Transaction batched envelope wrapping `cancel`
and `placeOrder` in a single op.

## What the precompile doesn't expose

Looking at the source, here's what's *not* there (all of which we
considered):

- Maker rebate / fee discount.
- Time priority bonus or aging.
- Per-tick "iceberg" or hidden orders.
- Self-trade prevention (a maker's own order can match against itself —
  though doing so wastes gas and inventory).
- Post-only flag (would refuse a place that would immediately match).
- IOC/FOK flags.
- Oracle-pegged orders.
- Bracket orders.

It's intentionally minimal. The complexity is added by `placeFlip` for
auto-rotation; everything else is a baseline limit order book.

## What we'd find useful (suggestions, not requirements)

Things that, if added, would make Tempo CLOB more attractive to outside
MM builders:

1. **Atomic modify (cancel + place in one selector)**. Currently
   cancel+place is two txs, which means an MM that wants to re-price
   has a window where they're not in the book. Atomic modify keeps the
   book "thick" during MM rotation.

2. **`getOrdersByMaker(address) → Order[]`** view. Today, finding all
   our active orders requires iterating `getOrder(id)` against a known
   list of ids (which has to come from event logs the bot subscribed to).
   A maker-indexed view would simplify state recovery after disconnect.

3. **`PriceLevel` struct** view: `getLevel(pair, tick) → (head_id,
   tail_id, total_remaining)`. Useful for a maker to know whether
   they're alone or behind competition at a tick, without having to
   walk the linked list manually.

4. **Maker-side rebate proportional to spread provided**. The most
   common MM-incentivization mechanism in CLOBs. Without it, an
   incumbent who's been there forever has no economic reason to leave,
   and a newcomer has no economic incentive to challenge them at the
   same tick.

These are wishlist items. The protocol works without them; they would
just lower the friction for outsider MM operations.

---

*Status: Verified. All claims about matching algorithm, escrow, and
selectors derive from the chain workspace source plus on-chain
verification.*
