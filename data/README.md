# Data

## `tuning-sample.jsonl`

A 1.5k-event sample of the JSONL log emitted by a Tempo scanner
in observation-only mode. Captured 2026-05-01 from a fresh recon run
(no bot activity, just observing organic flow).

The sample contains:

- `head` — block-tip notifications (most frequent kind)
- `dex.order_filled` — observed fills on StablecoinDEX precompile
- `orderbook.book` — best bid/ask snapshots per pair
- `orderbook.tick` — per-tick liquidity snapshots
- `orderbook.order` — active order snapshots (full struct)
- `amm.rebalance_swap` — Fee-AMM rebalance events (rare)

Other kinds (`dex.order_placed`, `dex.order_cancelled`,
`dex.pair_created`, `fee.user_token_set`, `tip403.*`, `keychain.*`)
are filtered out for the sample size to be manageable.

The sample is **enough to exercise [`tools/recon-report.py`](../tools/recon-report.py)
end-to-end**:

```bash
python3 tools/recon-report.py --jsonl data/tuning-sample.jsonl
```

You'll see decision gate **G2 FAIL — low fill-rate** because the sample
window is small and the deeper-tick book is empty. That's the empirical
verdict; it matches what's described in the docs.

## Schema notes

- `ts_ms` — Unix epoch milliseconds (UTC).
- `kind` — event type, dot-namespaced (e.g. `dex.order_filled`).
- `label` — human-readable identifier; not parsed.
- `fields` — schema-stable per-kind payload. See
  [`docs/02-precompile-catalog.md`](../docs/02-precompile-catalog.md) and
  the source of `recon-report.py` for the per-kind field expectations.

## Producing your own sample

Any Tempo scanner that subscribes to:

- `eth_subscribe("newHeads")`
- `eth_subscribe("logs", {"address": <DEX_PRECOMPILE_ADDRESS>})` — DEX events
- (optional) `eth_subscribe("logs", {"address": <FEE_AMM_ADDRESS>})` — Fee-AMM events

…and emits the matching events in the JSONL schema above will produce
data that `recon-report.py` can consume.

The reference scanner is the `tempo-nexora-bot` (private). If you'd like
to write your own, the architecture inferred in
[`docs/01-architecture-from-outside.md`](../docs/01-architecture-from-outside.md)
should be enough to start.

## Privacy / sanitization

Addresses in the sample are real on-chain addresses (no anonymization).
Chain data is public; addresses appear in the public mainnet ledger.
We don't include any wallet privkeys, session keys, or other off-chain
credentials.
