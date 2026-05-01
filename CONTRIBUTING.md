# Contributing

This is primarily a research log, not an active codebase. That said, the
following kinds of contributions are very welcome:

## Corrections

If any factual claim in `docs/` is wrong, open a PR with the correction
and a citation (block number + `cast` command, or a Tempo team statement).
Be specific about the error: "in `docs/03-orderbook-semantics.md` paragraph
4, the claim *X* is wrong because *Y*".

The "Status of findings" section in the main README distinguishes Verified
/ Inferred / Hypothesis. A correction that promotes a Hypothesis to Verified
(or refutes one) is high-value.

## Extensions

The MEV strategy survey in `docs/06-mev-strategies-survey.md` is not
exhaustive. If you've analyzed a different edge — flash loan composability,
TIP-403 policy edge cases, validator-side ordering — and found a real or
dormant opportunity, contribute the analysis under `docs/06-mev-strategies-survey.md`
or as a separate file `docs/06b-<your-strategy>.md`.

## Tools

Tools under `tools/` are intentionally minimal. Pull requests that:

- Add a new analysis dimension to `recon-report.py`
- Generalize `extract-selectors.py` to handle Tempo Transaction envelope calldata
- Add a "since-last-block" mode to the growth monitor

are welcome. Keep dependencies stdlib-only where reasonable; this repo should
remain runnable on a fresh Python 3.11 install.

## What this repo is not

- A trading bot. The flip-grid bot that produced this knowledge is not here.
- A user-facing product. There's no UI, no SaaS hook, nothing to register for.
- A Tempo official document. Everything in here is the result of black-box
  observation; if Tempo team contradicts something, they win.

## Contact

For anything sensitive (security finding on a Tempo precompile, undisclosed
infrastructure pattern), open a GitHub private security advisory on this
repo, or DM the maintainer ([@gidixi](https://github.com/gidixi)) directly.

For everything else, GitHub issues are the right place.

Maintainer: **Giuseppe De Solda** ([@gidixi](https://github.com/gidixi)).
