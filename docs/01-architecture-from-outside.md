# Tempo Architecture — From the Outside

> What an outside developer infers about Tempo's architecture by reading
> public docs, browsing the source workspace, and observing on-chain
> activity. Not a substitute for the official architecture documentation;
> a complement to it.

## High-level picture

Tempo is a payment-focused EVM L1 built on:

- **Reth SDK** (Paradigm) for EVM execution
- **Commonware Simplex** for consensus (sub-second finality)
- **Enshrined precompiles** for protocol-native features that would normally
  be smart contracts on other chains

Chain ID **4217**. Block time observed ~0.5s. Most blocks at time of writing
are empty (`gas_used = 0`), reflecting early-stage adoption.

## The "precompiles as protocol features" pattern

Tempo's distinctive design choice: features that are typically smart
contracts on other chains are **enshrined as EVM precompiles** with
custom logic at the execution-layer level. The advantage is performance
(native code, low gas, no contract storage cost) and predictable upgrade
path (precompile addresses are stable across versions). The cost is that
ABIs and behaviors are not as discoverable as standard contract artifacts.

Enshrined precompiles observed (full catalog: [`02-precompile-catalog.md`](02-precompile-catalog.md)):

| Address | Purpose |
|---|---|
| `0xdec0…0000` | StablecoinDEX (CLOB) |
| `0xfeec…` | TipFeeManager + Fee-AMM |
| `0x403c…` | TIP-403 Policy Registry |
| `0x20fc…` | TIP-20 Factory |
| `0x20c0…0000` | pathUSD (default fee token) |
| `0xAAAA…` | Account Keychain (session keys) |
| `0xCCCC…` | Validator Config |
| `0xFDC0…` | Address Registry (T3+) |
| `0x5165…` | Signature Verifier (T3+) |
| `0x4E4F4E4345…` | Nonce Manager (2D nonces) |

## Transaction lifecycle (inferred)

```
User Transaction → JSON-RPC / WS / HTTP
   → Transaction Pool
       payment lane classification (TIP-1009)
       2D nonce tracking
       admission ranking
   → Payload Builder
       lane-aware ordering
       Tempo Transaction batching
       Fee AMM integration
   → EVM Execution (revm)
       precompile dispatch for protocol features
   → Simplex Consensus (Commonware)
   → RocksDB storage
```

This is consistent with observed behavior: tx ordering within a block
appears to use `CoinbaseTipOrdering` (gas-price ranking) for both
the standard pool and the 2D-nonce pool. Lane-based priority *exists* in
the codebase but did not appear to give a precompile-call boost in our
testing — DEX precompile calls compete with regular txs at raw gas-price
in the 2-pool merger.

## Tempo Transactions and 2D nonces

Tempo introduces "Tempo Transactions" — native smart accounts supporting:

- Batched operations (multiple actions in a single tx)
- Fee sponsorship (third party pays gas in alt fee token)
- Scheduled / delayed execution
- Session keys (via Account Keychain)

These use **2D nonces** (`(account, nonce_key) → nonce`) instead of
Ethereum's standard sequential nonce. Each `nonce_key` has independent
sequence tracking, allowing the same EOA to submit multiple parallel
transactions without serialization.

Practical consequence: a single sender can submit N concurrent orders to
the StablecoinDEX in the same block, one per nonce_key. A standard EOA
(sequential nonce) is limited to one tx per block.

This was an angle we considered exploiting (parallel order placement
to bypass FIFO loss against the incumbent MM), but the deeper-tick
empty-book problem made the throughput advantage moot. See
[`07-d1-live-postmortem.md`](07-d1-live-postmortem.md) and
[`06-mev-strategies-survey.md`](06-mev-strategies-survey.md).

## TIP family — protocol primitives

Tempo's protocol features are documented as TIPs (Tempo Improvement
Proposals). The ones materially relevant to MEV / MM analysis:

| TIP | Title | Where to find |
|---|---|---|
| TIP-20 | Enshrined ERC-20 with payment lanes | precompile `0x20…` |
| TIP-1009 | Payment lane classification | transaction pool |
| TIP-1036 | Fee AMM | precompile `0xfeec…` |
| TIP-403 | On-chain policy registry | precompile `0x403c…` |
| TIP-1003 (likely) | StablecoinDEX | precompile `0xdec0…0000` |

Specific TIP documents are in the public repo at `tips/` (in the chain
study workspace). A few features in production (Tempo Transaction
envelope, AccountKeychain) are in the codebase but not obviously matched
to a specific TIP number.

## The bridge stack — Tempo's V4 layer

A Uniswap V4 PoolManager is deployed at `0x33620f…` along with a
UniversalRouter at `0x1febb…`. A V4 hook at `0x7169a78a59f136876e724b648fbb339a42f46888`
intercepts swaps and routes them through the StablecoinDEX precompile
atomically (in `beforeSwap`). This hook handles ~35-39% of CLOB taker
volume and is Tempo official infrastructure (see
[`reverse-engineering/ownership-evidence.md`](../reverse-engineering/ownership-evidence.md)).

The bridge stack is the primary onramp for cross-chain stablecoin transfer
into Tempo's CLOB. Bridge inbound swaps are atomic with the source-chain
deposit; outbound swaps are atomic with the source-chain delivery. No
slow finality steps from the user's perspective — sub-second in, sub-second
out (subject to bridge solver latency).

## Validator economics

From observation:

- Validator set size: not publicly disclosed; small (likely single-digit
  to low-double-digit at current launch phase).
- Block production: validators rotate through slots; each slot ~0.5s.
- Validator revenue: comes from transaction fees + Fee-AMM rebalance rate
  (the validator-side of the AMM converts fee tokens to validator-preferred
  token at protocol rates).
- Validator allocation: at the current launch phase, validator slots are
  not yet open to outside applicants — a pattern common to early-stage
  PoS chains during bootstrap.

This is consistent with early-stage L1 operations. As the network
matures, validator participation typically broadens. Until that point,
ordering-MEV opportunities in PoS consensus systems are not yet
available to outside builders on Tempo.

## What Tempo is *not*

A few myths to dispel:

- **Not anonymous**: validator and treasury operations are visible on
  chain; the EOA-deployer pattern in [`reverse-engineering/ownership-evidence.md`](../reverse-engineering/ownership-evidence.md)
  shows clear protocol-team operation.
- **Not unconstrained**: Tempo is opinionated about payment use cases.
  Generic DeFi (lending, derivatives, AMM-as-product) is *possible* but the
  primitives are stablecoin-pair-centric.
- **Not yet active**: 14.75h of MEV survey + recon shows extremely low
  flow outside official infrastructure. The chain is in bootstrap phase.

## What Tempo is

- **A payment chain with enshrined CLOB**. Stablecoin pair trading is the
  protocol's first-class operation, not a dapp on top.
- **Sub-second finality** with reasonable consensus assumptions (Simplex
  is documented; relevant work is in Commonware library).
- **A research-quality codebase**: Reth-based, Rust-native, well-organized
  workspace, decent commit hygiene visible from the chain repo.
- **Early-stage, with high-quality primitives waiting for adoption to
  flip on the MEV/MM economics**.

That last point is the strategic situation for any outside builder. The
primitives are interesting; the volume is not.

---

*Status: Inferred. Architecture description derives from public source
inspection (`tempo-chain-study/tempo/`) plus on-chain observation. Tempo
team is the authoritative source for any disagreement.*
