#!/usr/bin/env python3
"""Recon report — passive book reconnaissance over Tempo StablecoinDEX.

Aggregates a JSONL log (kind: dex.order_placed/filled/cancelled,
orderbook.{book,tick,order}, dex.pair_created) emitted by a Tempo scanner
in observation-only mode, and produces a 7-section markdown report:

  1. Window — duration + block range
  2. Fill-rate per tick depth bucket (joined via order_id → tick)
  3. MM presence map (top makers per bucket, cumulative size posted)
  4. Taker mix per tick depth (who hits each level)
  5. Pair volume baseline
  6. PairCreated signal (new pairs in window)
  7. Decision gate (G1 PASS / G2 FAIL / G3 ANOMALY)

Default pair filter: USDC.e/pathUSD (base token
0x20c0…b9537d11c60e8b50). The order_id → tick join is computed in-window:
fills on orders placed before the window start are NOT mappable and are
counted as "unknown_tick" in the breakdown (still visible in aggregates).

Decision gate cutoffs (configurable):
  G1 PASS = fills @ depth ±100 ≥ target_min_fills (default 0.5/24h)
            AND distinct makers @ ±100 ≤ 2
  G2 FAIL = fills @ ±100 < target_min_fills OR makers @ ±100 ≥ 4
  G3 ANOMALY = any other interesting pattern (Fee-AMM TVL spike,
            PairCreated burst, taker concentration shift)

Usage:
    python3 tools/recon-report.py --jsonl path/to/log.jsonl
    python3 tools/recon-report.py --jsonl path/to/log.jsonl --output report.md
    python3 tools/recon-report.py --since 2026-04-30T18:00:00Z --pair USDT0
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

# TIP-20 token addresses (lowercase hex). Source of truth:
# tempo-nexora-bot/crates/adapter/src/constants.rs.
USDC_E = "0x20c000000000000000000000b9537d11c60e8b50"
PATH_USD = "0x20c0000000000000000000000000000000000000"
USDT0 = "0x20c000000000000000000000832dc71a90cd3331"

PAIR_NAMES = {
    USDC_E: "USDC.e",
    PATH_USD: "pathUSD",
    USDT0: "USDT0",
}

# Known MM addresses for labeling.
KNOWN_MAKERS = {
    "0x710f8c994064211f34469f71c483e1e0ab193f2e": "0x710f (flip-grid MM, $75k)",
    "0xc04ae144d8554c373f00c997fae3fbbb464d7414": "0xc04a (static-grid MM)",
    "0xac66413a3973e40ddec4357eff31ae3db77483d1": "0xac66 (us — bot wallet)",
    "0xe59f2f6ace8b9f985900f14462fbaa40385ce441": "0xe59f (dominant taker)",
    "0x39a296beeb7b99c7f32add70f64871f557ccce27": "0x39a2 (feeamm_arb operator)",
    "0x7169a78a59f136876e724b648fbb339a42f46888": "0x7169 (V4 hook)",
}

# Tick-depth buckets. Bucket = magnitude of |tick| range. Symmetric over bid/ask.
# Chain math: 1 tick = 0.1bp (PRICE_SCALE = 100_000). Quindi:
#   ±10  ≈ 1bp  → flip_grid 0x710f
#   ±100 ≈ 10bp → flip_grid post-087 target zone
#   ±200 ≈ 20bp → static_mm 0xc04a outer ring
BUCKETS: list[tuple[str, int, int]] = [
    ("0",       0,    0),
    ("1-9",     1,    9),
    ("10-24",   10,   24),
    ("25-49",   25,   49),
    ("50-99",   50,   99),
    ("100-199", 100,  199),
    ("200+",    200,  10_000),
]

DECISION_TARGET_FILLS_PER_DAY = 0.5
DECISION_MAX_MAKERS_PASS = 2
DECISION_MAX_MAKERS_FAIL = 4


def normalize_oid(raw: str) -> str:
    """Normalize order_id to canonical lowercase hex without 0x prefix.

    dex.order_{placed,filled,cancelled} emit hex (e.g. '0x421').
    orderbook.{order} emit decimal (e.g. '61').
    Same on-chain entity, different representation. We canonicalize to hex
    so the join works.
    """
    raw = str(raw).strip().lower()
    if not raw:
        return raw
    try:
        if raw.startswith("0x"):
            return f"{int(raw, 16):x}"
        return f"{int(raw):x}"
    except ValueError:
        return raw


def bucket_for(tick: int) -> str:
    """Return label of bucket containing |tick|."""
    a = abs(tick)
    for label, lo, hi in BUCKETS:
        if lo <= a <= hi:
            return label
    return "200+"


def parse_iso(s: str) -> int:
    """Parse ISO-8601 → ts_ms."""
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


def fmt_ts(ts_ms: int) -> str:
    return datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).isoformat()


def fmt_addr(addr: str) -> str:
    addr = addr.lower()
    if addr in KNOWN_MAKERS:
        return KNOWN_MAKERS[addr]
    return f"{addr[:6]}…{addr[-4:]}"


def fmt_size(micro: int) -> str:
    """Format 6-decimal micro-USD as $X.YZ."""
    return f"${micro / 1_000_000:,.2f}"


def load_jsonl(path: Path, since_ms: Optional[int], until_ms: Optional[int]) -> list[dict[str, Any]]:
    """Read NDJSON, return list of records in window."""
    if not path.exists():
        sys.exit(f"error: jsonl not found at {path}")
    out = []
    with path.open() as f:
        for ln, raw in enumerate(f, 1):
            raw = raw.strip()
            if not raw:
                continue
            try:
                rec = json.loads(raw)
            except json.JSONDecodeError as e:
                print(f"warn: skip line {ln}: {e}", file=sys.stderr)
                continue
            ts = rec.get("ts_ms")
            if ts is None:
                continue
            if since_ms and ts < since_ms:
                continue
            if until_ms and ts > until_ms:
                continue
            out.append(rec)
    return out


def hours_between(ts_a: int, ts_b: int) -> float:
    return max((ts_b - ts_a) / 1000.0 / 3600.0, 1e-6)


def render_report(records: list[dict[str, Any]], pair_base: str, pair_quote: str) -> str:
    """Build full markdown report."""
    if not records:
        return "# recon report\n\nempty window — no records.\n"

    records.sort(key=lambda r: r.get("ts_ms", 0))
    first_ts = records[0]["ts_ms"]
    last_ts = records[-1]["ts_ms"]
    duration_h = hours_between(first_ts, last_ts)

    # Block range
    blocks = [
        r["fields"].get("block")
        for r in records
        if r.get("kind") == "head" and "fields" in r
    ]
    blocks = [b for b in blocks if b is not None]
    block_first = min(blocks) if blocks else None
    block_last = max(blocks) if blocks else None

    pair_name = PAIR_NAMES.get(pair_base.lower(), pair_base[:10])

    # ---- Section 2/3: build order_id → (tick, maker, is_bid, token, ts_ms_placed)
    # from dex.order_placed events in window. Also track active orders snapshot
    # via orderbook.order events (more complete).
    order_meta: dict[str, dict[str, Any]] = {}  # order_id → {tick, maker, is_bid, token}

    for r in records:
        k = r.get("kind")
        f = r.get("fields", {})
        oid = normalize_oid(f.get("order_id", "")) if "order_id" in f else None
        if not oid:
            continue
        if k == "dex.order_placed":
            order_meta[oid] = {
                "tick": int(f.get("tick", 0)),
                "maker": str(f.get("maker", "")).lower(),
                "is_bid": bool(f.get("is_bid", False)),
                "token": str(f.get("token", "")).lower(),
                "amount": int(f.get("amount", 0)),
                "is_flip": bool(f.get("is_flip", False)),
                "flip_tick": int(f.get("flip_tick", 0)),
            }
        elif k == "orderbook.order":
            # orderbook.order is a snapshot (more complete): do not overwrite
            # if already present from order_placed.
            if oid not in order_meta:
                order_meta[oid] = {
                    "tick": int(f.get("tick", 0)),
                    "maker": str(f.get("maker", "")).lower(),
                    "is_bid": bool(f.get("is_bid", False)),
                    "token": "",  # snapshot does not emit token; left empty
                    "amount": int(f.get("amount", 0)),
                    "is_flip": bool(f.get("is_flip", False)),
                    "flip_tick": int(f.get("flip_tick", 0)),
                }

    # Filter helper: is the order on the target pair?
    def order_on_pair(meta: dict[str, Any]) -> bool:
        token = meta.get("token", "")
        # token empty (snapshot only) → assume target pair if plausible
        # via maker; excluding would be more conservative. We keep it IN as "unknown".
        if not token:
            return True
        return token.lower() == pair_base.lower()

    # ---- Section 2: fills bucketed by depth on target pair
    fill_by_bucket: dict[str, int] = Counter()
    fill_volume_by_bucket: dict[str, int] = Counter()
    fill_takers_by_bucket: dict[str, Counter] = defaultdict(Counter)
    fill_makers_by_bucket: dict[str, Counter] = defaultdict(Counter)
    fill_unknown_tick = 0
    fill_unknown_pair = 0

    for r in records:
        if r.get("kind") != "dex.order_filled":
            continue
        f = r.get("fields", {})
        oid = normalize_oid(f.get("order_id", ""))
        amount = int(f.get("amount_filled", 0))
        taker = str(f.get("taker", "")).lower()
        maker = str(f.get("maker", "")).lower()
        meta = order_meta.get(oid)
        if not meta:
            fill_unknown_tick += 1
            continue
        if not order_on_pair(meta):
            fill_unknown_pair += 1
            continue
        bkt = bucket_for(meta["tick"])
        fill_by_bucket[bkt] += 1
        fill_volume_by_bucket[bkt] += amount
        fill_takers_by_bucket[bkt][taker] += 1
        fill_makers_by_bucket[bkt][maker] += 1

    # ---- Section 3: MM presence — orders placed per bucket per maker
    placed_makers_by_bucket: dict[str, Counter] = defaultdict(Counter)
    placed_size_by_bucket_maker: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for oid, meta in order_meta.items():
        if not order_on_pair(meta):
            continue
        bkt = bucket_for(meta["tick"])
        mk = meta["maker"]
        placed_makers_by_bucket[bkt][mk] += 1
        placed_size_by_bucket_maker[bkt][mk] += meta.get("amount", 0)

    # Global MM concentration (across all buckets, on target pair)
    maker_global = Counter()
    for oid, meta in order_meta.items():
        if order_on_pair(meta):
            maker_global[meta["maker"]] += 1

    # ---- Section 5: PairCreated in window
    pair_created = []
    for r in records:
        if r.get("kind") != "dex.pair_created":
            continue
        f = r.get("fields", {})
        pair_created.append({
            "key": f.get("key", ""),
            "base": f.get("base", "").lower(),
            "quote": f.get("quote", "").lower(),
            "block": f.get("block"),
            "ts_ms": r.get("ts_ms"),
        })

    # ---- Section 4: volume baseline (from fills on target pair)
    total_fills_pair = sum(fill_by_bucket.values())
    total_volume_pair = sum(fill_volume_by_bucket.values())
    fills_per_hour = total_fills_pair / duration_h
    volume_per_hour = total_volume_pair / duration_h

    # ---- Section 6: orderbook current state — last orderbook.book per pair
    ob_book_latest = {}
    for r in records:
        if r.get("kind") != "orderbook.book":
            continue
        f = r.get("fields", {})
        key = f.get("pair_key", "")
        ob_book_latest[key] = {
            "best_bid_tick": f.get("best_bid_tick"),
            "best_ask_tick": f.get("best_ask_tick"),
            "has_liquidity": f.get("has_liquidity"),
            "block": f.get("block"),
            "ts_ms": r.get("ts_ms"),
        }

    # Last per-tick liquidity snapshot per pair+side
    tick_liq_latest = defaultdict(dict)  # pair → {(side, tick): liq}
    tick_liq_block = {}  # pair → block
    for r in records:
        if r.get("kind") != "orderbook.tick":
            continue
        f = r.get("fields", {})
        pair = f.get("pair", "")
        block = f.get("block", 0)
        if pair in tick_liq_block and block < tick_liq_block[pair]:
            continue
        if pair not in tick_liq_block or block > tick_liq_block[pair]:
            tick_liq_block[pair] = block
            tick_liq_latest[pair] = {}
        tick_liq_latest[pair][(f.get("side"), int(f.get("tick", 0)))] = int(f.get("liq", 0))

    # ---- Decision gate evaluation
    bucket_100 = fill_by_bucket.get("100-199", 0)
    makers_at_100 = len(fill_makers_by_bucket.get("100-199", Counter()))
    makers_placed_at_100 = len(placed_makers_by_bucket.get("100-199", Counter()))
    makers_at_100_total = max(makers_at_100, makers_placed_at_100)

    # Normalize fills @ ±100 to 24h equivalent
    fills_100_per_24h = bucket_100 * (24.0 / max(duration_h, 1e-6))

    if fills_100_per_24h >= DECISION_TARGET_FILLS_PER_DAY and makers_at_100_total <= DECISION_MAX_MAKERS_PASS:
        gate = "G1 PASS"
        gate_reason = (
            f"fill-rate @±100-199 = {fills_100_per_24h:.2f}/24h ≥ {DECISION_TARGET_FILLS_PER_DAY} "
            f"AND distinct makers @±100-199 = {makers_at_100_total} ≤ {DECISION_MAX_MAKERS_PASS}"
        )
        gate_action = (
            "Proceed to validation run: deploy capital, re-launch flip_grid "
            "with offset=100, watch 24-48h."
        )
    elif fills_100_per_24h < DECISION_TARGET_FILLS_PER_DAY:
        gate = "G2 FAIL — low fill-rate"
        gate_reason = (
            f"fill-rate @±100-199 = {fills_100_per_24h:.2f}/24h < {DECISION_TARGET_FILLS_PER_DAY}: "
            f"deep tick does not receive enough taker flow to justify capital tied up."
        )
        gate_action = (
            "MM strategy not viable on Tempo at this time. Consider hold + monitor "
            "or pivot to Fee-AMM rebalance arb (requires Fee-AMM TVL ≥ $1k)."
        )
    elif makers_at_100_total >= DECISION_MAX_MAKERS_FAIL:
        gate = "G2 FAIL — dense competition"
        gate_reason = (
            f"distinct makers @±100-199 = {makers_at_100_total} ≥ {DECISION_MAX_MAKERS_FAIL}: "
            f"FIFO loss risk even at deeper ticks."
        )
        gate_action = (
            "Reconsider approach: 2D-nonce parallel poster or Fee-AMM rebalance arb."
        )
    else:
        gate = "G3 ANOMALY"
        gate_reason = (
            f"fill-rate @±100-199 = {fills_100_per_24h:.2f}/24h, "
            f"makers = {makers_at_100_total}: gray zone, needs human review."
        )
        gate_action = "Inspect Section 3 (MM presence) and Section 4 (taker mix) before deciding."

    # ===========================================================================
    # Render markdown
    # ===========================================================================
    lines: list[str] = []
    lines.append(f"# Tempo MM Recon Report — pair {pair_name}/{PAIR_NAMES.get(pair_quote.lower(), pair_quote[:10])}")
    lines.append("")
    lines.append(f"Generated: {datetime.now(tz=timezone.utc).isoformat()}")
    lines.append("")

    # Section 1: window
    lines.append("## 1. Window")
    lines.append("")
    lines.append(f"- Records: {len(records):,}")
    lines.append(f"- First ts: {fmt_ts(first_ts)}")
    lines.append(f"- Last ts:  {fmt_ts(last_ts)}")
    lines.append(f"- Duration: {duration_h:.2f} h")
    if block_first and block_last:
        lines.append(f"- Block range: {block_first:,} → {block_last:,} ({block_last - block_first:,} blocks)")
    lines.append("")

    # Section 2: fill-rate per tick depth
    lines.append(f"## 2. Fill-rate per tick depth ({pair_name}/{PAIR_NAMES.get(pair_quote.lower(), pair_quote[:10])})")
    lines.append("")
    lines.append(f"Total fills on pair: **{total_fills_pair:,}** in {duration_h:.2f}h "
                 f"= **{fills_per_hour:.2f}/h** = **{fills_per_hour * 24:.1f}/24h**")
    lines.append(f"Total volume: **{fmt_size(total_volume_pair)}** "
                 f"({fmt_size(int(volume_per_hour))}/h)")
    lines.append("")
    lines.append("Per-bucket breakdown:")
    lines.append("")
    lines.append("| Bucket (|tick|) | bp range | Fills | Fills/24h | Volume | Avg/fill |")
    lines.append("|---|---|---:|---:|---:|---:|")
    for label, lo, hi in BUCKETS:
        n = fill_by_bucket.get(label, 0)
        v = fill_volume_by_bucket.get(label, 0)
        per_24h = n * (24.0 / max(duration_h, 1e-6))
        avg = v / n if n else 0
        bp_range = f"{lo / 10:.1f}-{hi / 10:.1f}bp" if hi < 10000 else f"{lo / 10:.1f}bp+"
        if label == "0":
            bp_range = "0bp (mid)"
        lines.append(f"| ±{label} | {bp_range} | {n} | {per_24h:.2f} | {fmt_size(v)} | {fmt_size(int(avg))} |")
    if fill_unknown_tick or fill_unknown_pair:
        lines.append(f"| (unknown) | order_id not seen in window: {fill_unknown_tick} · off-pair: {fill_unknown_pair} | | | | |")
    lines.append("")

    # Section 3: MM presence map
    lines.append("## 3. MM presence map")
    lines.append("")
    lines.append("Orders placed in window per maker × tick bucket (target pair):")
    lines.append("")
    if not placed_makers_by_bucket:
        lines.append("_no order_placed events in window — MM behaviour not observable._")
    else:
        # Top makers global
        lines.append("**Top makers (global, target pair):**")
        lines.append("")
        for mk, n in maker_global.most_common(10):
            lines.append(f"- `{fmt_addr(mk)}` — {n} placements")
        lines.append("")
        lines.append("**Per-bucket top makers:**")
        lines.append("")
        for label, lo, hi in BUCKETS:
            counts = placed_makers_by_bucket.get(label, Counter())
            if not counts:
                continue
            sizes = placed_size_by_bucket_maker.get(label, {})
            lines.append(f"### ±{label}")
            for mk, n in counts.most_common(5):
                size = sizes.get(mk, 0)
                lines.append(f"- `{fmt_addr(mk)}` — {n} orders, {fmt_size(size)} cumulative")
            lines.append("")

    # Section 4: taker mix per depth
    lines.append("## 4. Taker mix per tick depth")
    lines.append("")
    if not fill_takers_by_bucket:
        lines.append("_no fills on target pair — taker behaviour not observable._")
    else:
        for label, lo, hi in BUCKETS:
            counts = fill_takers_by_bucket.get(label, Counter())
            if not counts:
                continue
            lines.append(f"### ±{label} ({fill_by_bucket.get(label, 0)} fills)")
            for tk, n in counts.most_common(5):
                lines.append(f"- `{fmt_addr(tk)}` — {n} hits")
            lines.append("")

    # Section 5: book state + liquidity snapshot
    lines.append("## 5. Orderbook current state")
    lines.append("")
    if not ob_book_latest:
        lines.append("_no orderbook.book snapshots in window._")
    else:
        for key, st in ob_book_latest.items():
            short = key[:10] + "…"
            lines.append(f"- pair `{short}` block {st['block']}: best_bid_tick={st['best_bid_tick']} best_ask_tick={st['best_ask_tick']} has_liq={st['has_liquidity']}")
    lines.append("")
    if tick_liq_latest:
        lines.append("**Liquidity by tick (latest snapshot):**")
        lines.append("")
        for pair, ticks in tick_liq_latest.items():
            lines.append(f"### {pair}")
            for (side, tick), liq in sorted(ticks.items(), key=lambda x: (x[0][0], x[0][1])):
                lines.append(f"- {side} @{tick:+d}: {fmt_size(liq)}")
            lines.append("")

    # Section 6: PairCreated signal
    lines.append("## 6. PairCreated events")
    lines.append("")
    if not pair_created:
        lines.append("_zero new pairs created in window._")
    else:
        lines.append(f"{len(pair_created)} new pair(s):")
        lines.append("")
        for p in pair_created[:20]:
            base_name = PAIR_NAMES.get(p["base"], p["base"][:10] + "…")
            quote_name = PAIR_NAMES.get(p["quote"], p["quote"][:10] + "…")
            lines.append(f"- block {p['block']}: {base_name}/{quote_name} (key {p['key'][:10]}…)")
        if len(pair_created) > 20:
            lines.append(f"- … {len(pair_created) - 20} more")
    lines.append("")

    # Section 7: decision gate
    lines.append("## 7. Decision gate")
    lines.append("")
    lines.append(f"**Gate: {gate}**")
    lines.append("")
    lines.append(f"_Reason_: {gate_reason}")
    lines.append("")
    lines.append(f"_Action_: {gate_action}")
    lines.append("")
    lines.append("Cutoff parameters (configurable):")
    lines.append(f"- target_min_fills_per_24h = {DECISION_TARGET_FILLS_PER_DAY}")
    lines.append(f"- max_makers_pass = {DECISION_MAX_MAKERS_PASS}")
    lines.append(f"- max_makers_fail = {DECISION_MAX_MAKERS_FAIL}")
    lines.append("")

    # Footer
    lines.append("---")
    lines.append("")
    lines.append(f"_Records: {len(records):,} · pair_filter: {pair_name}/{PAIR_NAMES.get(pair_quote.lower(), pair_quote[:10])} · "
                 f"unknown_tick: {fill_unknown_tick} · off_pair: {fill_unknown_pair}_")

    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description="Tempo MM recon report (passive book reconnaissance)")
    p.add_argument("--jsonl", default="logs/recon-24h.jsonl",
                   help="path to JSONL log (default: logs/recon-24h.jsonl)")
    p.add_argument("--since", default=None,
                   help="ISO-8601 lower bound (e.g. 2026-05-01T18:00:00Z)")
    p.add_argument("--until", default=None,
                   help="ISO-8601 upper bound")
    p.add_argument("--pair", default="USDC.e",
                   help="pair filter by base name or address (default: USDC.e)")
    p.add_argument("--quote", default="pathUSD",
                   help="quote filter (default: pathUSD)")
    p.add_argument("--output", default=None,
                   help="output path (default: stdout)")
    args = p.parse_args()

    # Resolve token addresses by name
    name_to_addr = {v: k for k, v in PAIR_NAMES.items()}
    if args.pair in name_to_addr:
        pair_base = name_to_addr[args.pair]
    elif args.pair.lower().startswith("0x"):
        pair_base = args.pair.lower()
    else:
        sys.exit(f"error: unknown pair '{args.pair}' — use one of {list(PAIR_NAMES.values())} or hex address")
    if args.quote in name_to_addr:
        pair_quote = name_to_addr[args.quote]
    elif args.quote.lower().startswith("0x"):
        pair_quote = args.quote.lower()
    else:
        sys.exit(f"error: unknown quote '{args.quote}'")

    since_ms = parse_iso(args.since) if args.since else None
    until_ms = parse_iso(args.until) if args.until else None

    records = load_jsonl(Path(args.jsonl), since_ms, until_ms)
    if not records:
        sys.exit("error: no records in window")

    md = render_report(records, pair_base, pair_quote)

    if args.output:
        Path(args.output).write_text(md)
        print(f"report written: {args.output} ({len(md):,} bytes)", file=sys.stderr)
    else:
        print(md)


if __name__ == "__main__":
    main()
