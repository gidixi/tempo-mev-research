# Tempo MEV Research

> Field notes from running a market-making bot live on Tempo mainnet for 4 weeks.
> Reverse engineering, math gotchas, on-chain forensics, and a feasibility verdict
> on every MEV strategy theoretically possible on the chain.

**What this is**: an independent research log written by a single developer who
deployed real capital ($200) on Tempo mainnet, ran a flip-grid market-making bot
against the dominant on-chain MM (`0x710f…`), failed economically, and turned the
debris into a complete picture of how the chain actually works under the hood.

**Who should read this**:

- The Tempo core team — this is what an outside builder learns about your
  chain in a month of full-time work. Some sections may surface gaps or
  surprises; everything is reproducible and offered constructively.
- Future builders evaluating Tempo — read this before you commit capital.
- L1 researchers — the orderbook + Fee-AMM precompile combo is unusual
  and worth studying.
- MEV researchers — the dormant-edge inventory in
  `06-mev-strategies-survey.md` is yours to either confirm or refute.

**What you won't find here**: working strategy code, current trades, anything
that gives the reader an unfair advantage. The point is the *map*, not the gold.

---

## Headline findings

1. **There is one market maker on Tempo.** A single address (`0x710f…3f2e`) holds
   roughly $75k–$150k of stablecoin grid liquidity at ±10 ticks on USDC.e/pathUSD
   and captures essentially 100% of taker flow on that pair. Verified by 1h of
   passive observation: 90 fills, single maker, 84% taker concentration on one
   V4 hook. Detail: [`docs/05-actors-on-tempo.md`](docs/05-actors-on-tempo.md).

2. **The dominant V4 hook is Tempo official infrastructure, not third-party MEV.**
   `0x7169…6888` is deployed by the same EOA (`0x2932f0…a232`, nonce 48) as the
   V4 PoolManager and UniversalRouter. `tokenJar` is permanently empty (no fee
   capture). The hook routes ~35–39% of bridge volume into the CLOB atomically,
   making mempool-style front-running structurally impossible. Evidence:
   [`reverse-engineering/ownership-evidence.md`](reverse-engineering/ownership-evidence.md).

3. **The on-chain price scale is 0.1bp per tick, not 1bp.** `PRICE_SCALE = 100_000`
   in the StablecoinDEX precompile. Strategy code that assumes `tick = 1bp` (a
   natural assumption coming from Uniswap V3 / Curve mental models) overstates
   profit by 10×. We discovered this only after a `withdraw` failed because we
   had requested 100M micro from a $99.99 escrow. Detail:
   [`docs/08-price-scale-math-bug.md`](docs/08-price-scale-math-bug.md).

4. **Three undocumented (or under-documented) precompile selectors exist**:
   `quoteSwapExactAmountIn(address,address,uint128)`,
   `swapExactAmountIn(address,address,uint128,uint128)`,
   `withdraw(address,uint128)`.
   They were extracted by reverse-engineering the V4 hook's calldata, not from
   any public interface. Catalog:
   [`docs/02-precompile-catalog.md`](docs/02-precompile-catalog.md).

5. **Every public MEV edge on Tempo is currently dormant.** Bridge mirror,
   Fee-AMM rebalance arb, fee-token sandwich, key-revoke race, pause
   pre-position, blacklist front-run — six strategies surveyed against 14.75h
   of live data. All six fail the same test: theoretical opportunity divided by
   observed activity is over 100×. The chain is early-stage; capital deployed
   to capture these edges today loses to gas. Survey:
   [`docs/06-mev-strategies-survey.md`](docs/06-mev-strategies-survey.md).

If even one of those is news to you, this repo is worth a half hour.

---

## Structure

| Path | What it is |
|---|---|
| [`docs/00-overview.md`](docs/00-overview.md) | Context, methodology, what was tested with what capital, status of each finding |
| [`docs/01-architecture-from-outside.md`](docs/01-architecture-from-outside.md) | Tempo's architecture as inferred from external observation: Reth + Simplex + precompile-as-protocol pattern |
| [`docs/02-precompile-catalog.md`](docs/02-precompile-catalog.md) | Full list of enshrined precompiles + their selectors, including 3 not in the public ABI |
| [`docs/03-orderbook-semantics.md`](docs/03-orderbook-semantics.md) | Tick math, FIFO matching, `placeFlip` atomic auto-rotation, escrow accounting |
| [`docs/04-fee-amm-mechanics.md`](docs/04-fee-amm-mechanics.md) | Constant-rate AMM model, `rebalanceSwap` edge, why the arb is currently dormant |
| [`docs/05-actors-on-tempo.md`](docs/05-actors-on-tempo.md) | Who's posting, who's taking, how the bridge stack composes |
| [`docs/06-mev-strategies-survey.md`](docs/06-mev-strategies-survey.md) | 6 strategies analyzed against real volume — verdict matrix |
| [`docs/07-d1-live-postmortem.md`](docs/07-d1-live-postmortem.md) | The live run: $200 deployed, 12 fills, $0 realized, recovery |
| [`docs/08-price-scale-math-bug.md`](docs/08-price-scale-math-bug.md) | Anatomy of a 10× discrepancy that survives test suites |
| [`docs/09-golden-rules.md`](docs/09-golden-rules.md) | 24 rules distilled from 4 weeks of failed and successful experiments |
| [`docs/10-feasibility-synthesis.md`](docs/10-feasibility-synthesis.md) | Cross-strategy synthesis + decision framework for future builders |
| [`tools/`](tools/) | Recon scripts: JSONL log analyzer, bytecode selector extractor, daily growth monitor |
| [`reverse-engineering/`](reverse-engineering/) | Bytecode dumps, decompiled excerpts, ownership evidence |
| [`data/`](data/) | Sample sanitized JSONL log for tool testing |

---

## Status of findings

Every claim in this repo carries one of three labels:

- **Verified** — checked on mainnet with `cast` or live bot logs. Reproducible.
- **Inferred** — derived from on-chain state + reverse engineering. High
  confidence but not directly stated by Tempo team.
- **Hypothesis** — pattern fits but alternative explanations exist.

All "headline findings" above are Verified.

---

## Reproducibility

Where possible, every finding includes the exact `cast` command or `jq` query
that produced the underlying number. The recon tools in `tools/` consume
the standard JSONL log format used by `tempo-nexora-bot` (the scanner this
research is based on); a sample log is included in `data/tuning-sample.jsonl`
so the analysis can be run end-to-end without spinning up a node.

```
# generate the recon report on the sample log
python3 tools/recon-report.py --jsonl data/tuning-sample.jsonl
```

---

## How this came to be

In April 2026 I started building a market-making bot on Tempo mainnet, in
parallel with reverse-engineering the dominant actors on the chain. The bot
went live on 2026-04-29 with $200 of capital and 12 fills crystallized $0
in profit due to two compounded bugs: a math error in the strategy code (10×
overstatement of expected profit) and a structural FIFO loss against the
incumbent MM at the same tick. The capital was recovered manually via
four `cast send` transactions; total gas cost $0.11.

That sequence — build, test, fail, post-mortem, fix — generated more
ground-truth knowledge about Tempo's CLOB precompile than I could have gotten
from any documentation. This repo is that knowledge, written for the next
person to walk this path.

---

## Author

**Giuseppe De Solda** — independent developer, deployed and operated the
flip-grid bot on Tempo mainnet from April 2026 through the D1 fail
documented in [`docs/07-d1-live-postmortem.md`](docs/07-d1-live-postmortem.md).

- GitHub: [@gidixi](https://github.com/gidixi)
- Issues / corrections: please open a GitHub issue on this repo.
- Tempo team: if you'd like to talk, GitHub issue or DM `@gidixi` works.

If anything in this repo is wrong, file an issue. If anything is useful,
attribution is appreciated but not required (MIT license).

---

## License

MIT. Use the analysis, the code, the tools, anything in here. Attribution is
appreciated but not required.
