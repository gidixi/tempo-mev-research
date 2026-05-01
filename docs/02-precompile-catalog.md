# Precompile Catalog

> Enshrined precompiles on Tempo, their addresses, and their selectors —
> including three that are not in any public ABI binding I could find.

## Address catalog

Source: `tempo/crates/contracts/src/precompiles/mod.rs` (chain workspace,
public).

| Constant | Address | Purpose |
|---|---|---|
| `STABLECOIN_DEX_ADDRESS` | `0xdec0000000000000000000000000000000000000` | Order-book DEX (CLOB) |
| `TIP_FEE_MANAGER_ADDRESS` | `0xfeec…` (full: see source) | Fee management + Fee-AMM |
| `PATH_USD_ADDRESS` (= `DEFAULT_FEE_TOKEN`) | `0x20C0000000000000000000000000000000000000` | pathUSD enshrined token |
| `TIP403_REGISTRY_ADDRESS` | `0x403c…` | TIP-403 Policy Registry |
| `TIP20_FACTORY_ADDRESS` | `0x20fc…` | TIP-20 token factory |
| `NONCE_PRECOMPILE_ADDRESS` | `0x4E4F4E4345…` (= `"NONCE"` in hex) | 2D nonce manager |
| `VALIDATOR_CONFIG_ADDRESS` | `0xCCCCCCCC…` | Validator config |
| `VALIDATOR_CONFIG_V2_ADDRESS` | `0xCCCCCCCC…01` | Validator config v2 (T3+) |
| `ACCOUNT_KEYCHAIN_ADDRESS` | `0xAAAAAAAA…` | Session keys |
| `ADDRESS_REGISTRY_ADDRESS` | `0xFDC0…` (T3+) | Address registry |
| `SIGNATURE_VERIFIER_ADDRESS` | `0x5165300000…` (T3+) | Signature verifier |

Some of the addresses use vanity prefixes (`0xCCCCCCCC…`, `0xAAAAAAAA…`,
`0xfeec…`) — easy to remember, hard to mistake.

## StablecoinDEX selectors

The CLOB precompile at `0xdec0…0000` exposes several selectors. The publicly
documented set covers the main user actions; three additional ones were
extracted by reverse-engineering the bridge V4 hook's calldata.

### Documented selectors (from public ABI bindings)

| Selector | Signature | Role |
|---|---|---|
| `0x...` | `placeOrder(token,amount,is_bid,tick)` | Place limit order |
| `0x...` | `placeFlip(token,amount,is_bid,tick,flip_tick)` | Place auto-rotating order |
| `0x...` | `cancel(uint128)` | Cancel order by ID |
| `0x...` | `withdraw(address,uint128)` | Withdraw token from internal balance |
| `0x...` | `balanceOf(address user, address token)` | View internal balance |
| `0x...` | `getOrder(uint128)` | View order state |

(Specific 4-byte selectors are in the public chain workspace; this catalog
focuses on what we *added* during reverse work, not what was already
documented.)

### Selectors extracted from V4 hook calldata (not in public bindings)

| Selector | Signature | Source |
|---|---|---|
| `0xe7c98f1a` | `quoteSwapExactAmountIn(address tokenIn, address tokenOut, uint128 amountIn) → uint128 amountOut` | Hook decompile + 4byte resolution |
| (inferred) | `swapExactAmountIn(address tokenIn, address tokenOut, uint128 amountIn, uint128 minOut) → uint128 amountOut` | Hook calldata pattern |
| (observed) | `withdraw(address token, uint128 amount)` | Used by hook to settle to user; in our `withdraw` semantics this is the same selector |

`quoteSwapExactAmountIn` is particularly useful: it lets a strategy compute
the precompile's own pricing for a hypothetical swap in one RPC call, which
is the canonical way to validate strategy math against chain reality. (See
[`08-price-scale-math-bug.md`](08-price-scale-math-bug.md) — having this
selector wired in pre-launch would have caught the 10× math bug in 30
seconds.)

### Verification

```bash
RPC=https://rpc.tempo.xyz
DEX=0xdec0000000000000000000000000000000000000
USDC_E=0x20c000000000000000000000b9537d11c60e8b50
PATH_USD=0x20C0000000000000000000000000000000000000

cast call $DEX "quoteSwapExactAmountIn(address,address,uint128)(uint128)" \
    $USDC_E $PATH_USD 19000000 --rpc-url $RPC
# → ~18998612 (= 1bp slippage, consistent with PRICE_SCALE = 100_000)
```

## TipFeeManager / Fee-AMM selectors

Source: `tempo/crates/precompiles/src/tip_fee_manager/dispatch.rs`.

| Selector | Signature | Purpose |
|---|---|---|
| `0x...` | `feeSwap(address userToken, address validatorToken, uint128 amountIn) → uint128` | User pays fee, swaps to validator-preferred token |
| `0x...` | `rebalanceSwap(address userToken, address validatorToken, uint128 amountOut, address to)` | Rebalance arb — pays caller 15bp on imbalance |
| `0x...` | `mint(address userToken, address validatorToken, uint128 amountUserToken)` | Add liquidity to Fee-AMM pool |
| `0x...` | `burn(address userToken, address validatorToken, uint128 share)` | Remove liquidity |
| `0x...` | `getPool(bytes32 pool_id)` | View pool state |
| `0x...` | `setUserToken(address)` | User-side fee token preference |
| `0x...` | `setValidatorToken(address)` | Validator-side preference |

Fee-AMM math (from `tempo/crates/transaction-pool/src/amm.rs:15-16`):

```rust
const M: u128 = 9970;     // user→validator rate (30bp fee)
const N: u128 = 9985;     // validator→user (rebalance) rate (15bp fee)
const SCALE: u128 = 10_000;
```

The 15bp `rebalance_swap` rate is the "MEV edge" — anyone calling
`rebalanceSwap` when reserves are imbalanced captures that 15bp on the
delta. See [`04-fee-amm-mechanics.md`](04-fee-amm-mechanics.md) for why
this is dormant today (TVL too low) but mechanically live.

## TIP-403 Policy Registry selectors

Less directly relevant for MEV, but visible in our scanner:

| Event topic | Decoded |
|---|---|
| `PolicyCreated` | New compliance policy registered |
| `Whitelist` | Address added/removed from policy whitelist |
| `Blacklist` | Address blacklisted under a policy |
| `CompoundPolicyCreated` | Composite policy (multiple sub-policies) |

Covered in [`06-mev-strategies-survey.md`](06-mev-strategies-survey.md)
strategies #5 and #6.

## Account Keychain selectors

Used for session-key delegation (Tempo Transaction envelope):

| Event topic | Decoded |
|---|---|
| `KeyAuthorized` | Session key delegated to an address |
| `KeyRevoked` | Session key revoked |
| `SpendingLimitUpdated` | Per-key spending limit changed |

Relevant for strategy #4 in the survey (key-revoke race; currently inactive).

## A note on documentation gaps

Three selectors not in public bindings (above) is a small footprint and
not unusual for an early-stage chain. Tempo's source workspace contains
the canonical implementation, so anyone willing to read Rust can find
everything.

That said, the typical EVM developer reaches for ABI bindings (TypeScript,
Rust, Python), not source. The recommended improvements that would help
outsider builders most:

1. **A canonical TS/Rust SDK** that exposes all selectors with proper
   types. The Rust `crates/contracts` is great as ABI source-of-truth
   but is internal to the chain workspace.
2. **The `quote*` family promoted to first-class API**. They're the
   right way to validate strategy math; without them, strategies
   reinvent price calculation and risk getting it wrong (see
   [`08-price-scale-math-bug.md`](08-price-scale-math-bug.md)).
3. **A visible `PRICE_SCALE` constant** in any consumer-facing doc. Today
   it's only in source.

These are documentation/SDK ergonomics, not protocol changes. Cheap to do,
high-impact for the next builder.

---

*Status: Documented selectors are Verified against the chain workspace
source. The three "extracted" selectors are Verified against live chain
calls. The recommendations in the closing section are Hypothesis (we
think they'd help, Tempo team has the actual roadmap).*
