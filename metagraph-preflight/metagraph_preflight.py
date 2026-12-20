#!/usr/bin/env python3
"""Metagraph Preflight: explainable, read-only Bittensor subnet health checks.

Zero third-party dependencies. It never signs transactions, never asks for a
wallet/key, and works offline from a metagraph JSON export. An optional
read-only Taoswap adapter can fetch a public metagraph snapshot without an
API key; that adapter is deliberately isolated from the tested core analyzer.
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

ALIASES = {
    "uid": ("uid", "UID", "neuron_uid", "id"),
    "hotkey": ("hotkey", "hotkey_ss58", "hotkey.ss58"),
    "coldkey": ("coldkey", "coldkey_ss58", "coldkey.ss58"),
    "stake": ("stake", "S", "total_stake", "stake_tao"),
    "incentive": ("incentive", "I"),
    "emission": ("emission", "E", "emissions"),
    "trust": ("trust", "T"),
    "consensus": ("consensus", "C"),
    "dividends": ("dividends", "D"),
    "validator_permit": ("validator_permit", "validatorPermit", "is_validator"),
    "active": ("active", "is_active"),
    "last_update": ("last_update", "lastUpdate", "last_update_block"),
    "axon": ("axon", "axon_info", "endpoint"),
}


def _nested_get(row: dict[str, Any], dotted: str) -> Any:
    cur: Any = row
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _first(row: dict[str, Any], names: Iterable[str]) -> Any:
    for name in names:
        value = _nested_get(row, name) if "." in name else row.get(name)
        if value is not None:
            return value
        # Some APIs nest ss58 under {"ss58": "..."}.
        raw = row.get(name)
        if isinstance(raw, dict):
            for key in ("ss58", "address", "value"):
                if raw.get(key) is not None:
                    return raw[key]
    return None


def _num(value: Any, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(float(value)) else default
    if isinstance(value, str):
        try:
            parsed = float(value.replace(",", ""))
            return parsed if math.isfinite(parsed) else default
        except ValueError:
            return default
    if isinstance(value, dict):
        for key in ("tao", "value", "amount", "rao"):
            if key in value:
                parsed = _num(value[key], default)
                return parsed / 1_000_000_000 if key == "rao" else parsed
    return default


def _bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "1"}:
            return True
        if lowered in {"false", "no", "0"}:
            return False
    return None


def _looks_like_neurons(value: Any) -> bool:
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(item, dict) for item in value)
        and any(_first(item, ALIASES["uid"]) is not None for item in value[:5])
    )


def _find_neuron_rows(payload: Any) -> list[dict[str, Any]]:
    if _looks_like_neurons(payload):
        return payload
    if isinstance(payload, dict):
        # Columnar export, e.g. {"uids": [...], "stake": [...]}.
        uid_values = None
        for key in ("uids", "uid", "UID"):
            if isinstance(payload.get(key), list):
                uid_values = payload[key]
                break
        if uid_values:
            rows: list[dict[str, Any]] = []
            for index, uid in enumerate(uid_values):
                row: dict[str, Any] = {"uid": uid}
                for key, values in payload.items():
                    if isinstance(values, list) and index < len(values):
                        row[key] = values[index]
                rows.append(row)
            return rows
        for key in ("neurons", "metagraph", "results", "data", "items", "rows"):
            if key in payload:
                found = _find_neuron_rows(payload[key])
                if found:
                    return found
        # Last resort: largest nested list of neuron-like dicts.
        candidates: list[list[dict[str, Any]]] = []

        def walk(value: Any) -> None:
            if _looks_like_neurons(value):
                candidates.append(value)
            elif isinstance(value, dict):
                for child in value.values():
                    walk(child)
            elif isinstance(value, list):
                for child in value:
                    walk(child)

        walk(payload)
        if candidates:
            return max(candidates, key=len)
    return []


def normalize(payload: Any) -> list[dict[str, Any]]:
    rows = _find_neuron_rows(payload)
    normalized: list[dict[str, Any]] = []
    for fallback_uid, row in enumerate(rows):
        uid_value = _first(row, ALIASES["uid"])
        try:
            uid = int(uid_value) if uid_value is not None else fallback_uid
        except (TypeError, ValueError):
            uid = fallback_uid
        axon = _first(row, ALIASES["axon"])
        if isinstance(axon, dict):
            ip = axon.get("ip") or axon.get("host") or ""
            port = axon.get("port") or ""
            endpoint = f"{ip}:{port}".strip(":")
        else:
            endpoint = str(axon or "")
        normalized.append(
            {
                "uid": uid,
                "hotkey": str(_first(row, ALIASES["hotkey"]) or ""),
                "coldkey": str(_first(row, ALIASES["coldkey"]) or ""),
                "stake": max(0.0, _num(_first(row, ALIASES["stake"]))),
                "incentive": max(0.0, _num(_first(row, ALIASES["incentive"]))),
                "emission": max(0.0, _num(_first(row, ALIASES["emission"]))),
                "trust": _num(_first(row, ALIASES["trust"])),
                "consensus": _num(_first(row, ALIASES["consensus"])),
                "dividends": max(0.0, _num(_first(row, ALIASES["dividends"]))),
                "validator_permit": _bool(_first(row, ALIASES["validator_permit"])),
                "active": _bool(_first(row, ALIASES["active"])),
                "last_update": _num(_first(row, ALIASES["last_update"]), -1),
                "endpoint": endpoint,
            }
        )
    return sorted(normalized, key=lambda item: item["uid"])


def _shares(values: list[float]) -> list[float]:
    total = sum(values)
    return [value / total for value in values] if total > 0 else [0.0] * len(values)


def _hhi(values: list[float]) -> float:
    return sum(share * share for share in _shares(values))


def _top_share(values: list[float], count: int) -> float:
    return sum(sorted(_shares(values), reverse=True)[:count])


def _gini(values: list[float]) -> float:
    clean = sorted(max(0.0, value) for value in values)
    if not clean or sum(clean) == 0:
        return 0.0
    weighted = sum((index + 1) * value for index, value in enumerate(clean))
    return (2 * weighted) / (len(clean) * sum(clean)) - (len(clean) + 1) / len(clean)


def _duplicates(rows: list[dict[str, Any]], field: str) -> dict[str, list[int]]:
    grouped: dict[str, list[int]] = defaultdict(list)
    for row in rows:
        value = str(row.get(field) or "").strip()
        if value and value not in {"0.0.0.0:0", "0:0", "None"}:
            grouped[value].append(int(row["uid"]))
    return {value: uids for value, uids in grouped.items() if len(uids) > 1}


def analyze(rows: list[dict[str, Any]], current_block: int | None = None) -> dict[str, Any]:
    if not rows:
        raise ValueError("No neuron rows found. Check the metagraph JSON format.")

    stakes = [row["stake"] for row in rows]
    incentives = [row["incentive"] for row in rows]
    emissions = [row["emission"] for row in rows]
    active_known = [row for row in rows if row["active"] is not None]
    validators = [row for row in rows if row["validator_permit"] is True]
    miners = [row for row in rows if row["validator_permit"] is not True]
    zero_incentive_miners = [row for row in miners if row["incentive"] <= 0]
    duplicate_coldkeys = _duplicates(rows, "coldkey")
    duplicate_endpoints = _duplicates(rows, "endpoint")

    stale: list[dict[str, Any]] = []
    if current_block is not None:
        stale = [
            row
            for row in rows
            if row["last_update"] >= 0 and current_block - row["last_update"] > 7200
        ]

    metrics = {
        "neurons": len(rows),
        "validators_with_permit": len(validators),
        "active_ratio": (
            sum(1 for row in active_known if row["active"]) / len(active_known)
            if active_known
            else None
        ),
        "stake_hhi": round(_hhi(stakes), 6),
        "stake_top5_share": round(_top_share(stakes, 5), 6),
        "stake_gini": round(_gini(stakes), 6),
        "incentive_hhi": round(_hhi(incentives), 6),
        "incentive_top_decile_share": round(_top_share(incentives, max(1, math.ceil(len(rows) * 0.10))), 6),
        "emission_hhi": round(_hhi(emissions), 6),
        "zero_incentive_miner_ratio": round(
            len(zero_incentive_miners) / len(miners), 6
        )
        if miners
        else 0.0,
        "duplicate_coldkey_groups": len(duplicate_coldkeys),
        "duplicate_endpoint_groups": len(duplicate_endpoints),
        "stale_neurons_over_7200_blocks": len(stale) if current_block is not None else None,
        "median_trust": round(statistics.median([row["trust"] for row in rows]), 6),
        "median_consensus": round(
            statistics.median([row["consensus"] for row in rows]), 6
        ),
    }

    findings: list[dict[str, str]] = []

    def add(severity: str, code: str, evidence: str, action: str) -> None:
        findings.append(
            {
                "severity": severity,
                "code": code,
                "evidence": evidence,
                "recommended_action": action,
            }
        )

    if metrics["active_ratio"] is not None and metrics["active_ratio"] < 0.75:
        add(
            "high",
            "LOW_ACTIVE_RATIO",
            f"Only {metrics['active_ratio']:.1%} of neurons with known status are active.",
            "Check axon reachability and validator query success before changing incentives.",
        )
    if metrics["stake_top5_share"] > 0.65:
        add(
            "high",
            "STAKE_CONCENTRATION",
            f"Top 5 UIDs hold {metrics['stake_top5_share']:.1%} of observed stake.",
            "Review validator diversity and whether a small set can dominate consensus.",
        )
    elif metrics["stake_top5_share"] > 0.45:
        add(
            "medium",
            "STAKE_CONCENTRATION",
            f"Top 5 UIDs hold {metrics['stake_top5_share']:.1%} of observed stake.",
            "Track concentration across snapshots; avoid treating one snapshot as proof of collusion.",
        )
    if metrics["incentive_top_decile_share"] > 0.80:
        add(
            "medium",
            "INCENTIVE_CONCENTRATION",
            f"Top decile of UIDs receives {metrics['incentive_top_decile_share']:.1%} of incentive.",
            "Inspect scoring saturation and whether capable miners are being crowded out.",
        )
    if metrics["zero_incentive_miner_ratio"] > 0.50:
        add(
            "medium",
            "MANY_ZERO_INCENTIVE_MINERS",
            f"{metrics['zero_incentive_miner_ratio']:.1%} of non-validator UIDs have zero incentive.",
            "Separate new/immune, offline, and genuinely low-quality miners before pruning decisions.",
        )
    if duplicate_coldkeys:
        add(
            "medium",
            "SHARED_COLDKEYS",
            f"{len(duplicate_coldkeys)} coldkey(s) control multiple UIDs.",
            "Review Sybil exposure; shared ownership alone is not proof of abuse.",
        )
    if duplicate_endpoints:
        add(
            "medium",
            "SHARED_ENDPOINTS",
            f"{len(duplicate_endpoints)} axon endpoint(s) are shared by multiple UIDs.",
            "Verify whether endpoints are intentional relays or duplicated miner infrastructure.",
        )
    if stale:
        add(
            "high",
            "STALE_NEURONS",
            f"{len(stale)} neuron(s) have last_update more than 7,200 blocks behind.",
            "Check validator liveness and weight-setting cadence at the snapshot block.",
        )
    if not findings:
        add(
            "info",
            "NO_MAJOR_SIGNAL",
            "No configured concentration, activity, duplication, or staleness threshold was crossed.",
            "Keep comparing snapshots; a clean snapshot does not prove long-term health.",
        )

    penalty = sum(
        {"high": 18, "medium": 8, "low": 3, "info": 0}[finding["severity"]]
        for finding in findings
    )
    health_score = max(0, min(100, 100 - penalty))
    return {
        "tool": "Metagraph Preflight",
        "mode": "read-only/offline-core",
        "health_score": health_score,
        "metrics": metrics,
        "findings": findings,
        "disclaimer": (
            "Explainable triage only. Concentration or shared infrastructure is a "
            "signal to investigate, not proof of collusion or abuse."
        ),
    }


def compare(
    before: list[dict[str, Any]], after: list[dict[str, Any]]
) -> dict[str, Any]:
    old = {row["uid"]: row for row in before}
    new = {row["uid"]: row for row in after}
    common = sorted(set(old) & set(new))
    stake_deltas = [abs(new[uid]["stake"] - old[uid]["stake"]) for uid in common]
    incentive_deltas = [
        abs(new[uid]["incentive"] - old[uid]["incentive"]) for uid in common
    ]
    return {
        "uids_added": sorted(set(new) - set(old)),
        "uids_removed": sorted(set(old) - set(new)),
        "common_uids": len(common),
        "mean_abs_stake_delta": round(statistics.mean(stake_deltas), 6)
        if stake_deltas
        else 0.0,
        "mean_abs_incentive_delta": round(statistics.mean(incentive_deltas), 6)
        if incentive_deltas
        else 0.0,
        "validator_permits_before": sum(
            1 for row in before if row["validator_permit"] is True
        ),
        "validator_permits_after": sum(
            1 for row in after if row["validator_permit"] is True
        ),
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Metagraph Preflight Report",
        "",
        f"**Health score:** {report['health_score']}/100",
        "",
        "## Metrics",
        "",
    ]
    for key, value in report["metrics"].items():
        lines.append(f"- `{key}`: {value}")
    lines.extend(["", "## Findings", ""])
    for finding in report["findings"]:
        lines.extend(
            [
                f"### [{finding['severity'].upper()}] {finding['code']}",
                f"- Evidence: {finding['evidence']}",
                f"- Recommended action: {finding['recommended_action']}",
                "",
            ]
        )
    if "drift" in report:
        lines.extend(["## Snapshot drift", "", "```json", json.dumps(report["drift"], indent=2), "```", ""])
    lines.extend([f"> {report['disclaimer']}", ""])
    return "\n".join(lines)


def load_json(path: str) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def fetch_taoswap(netuid: int) -> Any:
    """Optional public, read-only adapter. No account, key, wallet, or signing."""
    url = f"https://api.taoswap.org/metagraph/{netuid}/"
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "metagraph-preflight/0.1"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310 - fixed HTTPS host
        return json.loads(response.read().decode("utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", help="Metagraph JSON export")
    source.add_argument(
        "--fetch-netuid",
        type=int,
        help="Fetch public metagraph via Taoswap's no-key read-only API",
    )
    parser.add_argument("--compare", help="Earlier metagraph JSON snapshot")
    parser.add_argument("--current-block", type=int)
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--output", help="Write report to this path instead of stdout")
    args = parser.parse_args(argv)

    try:
        payload = load_json(args.input) if args.input else fetch_taoswap(args.fetch_netuid)
        rows = normalize(payload)
        report = analyze(rows, current_block=args.current_block)
        if args.compare:
            report["drift"] = compare(normalize(load_json(args.compare)), rows)
    except Exception as exc:  # CLI boundary: concise, no stack trace for judges/users.
        print(f"error: {exc}", file=sys.stderr)
        return 2

    rendered = (
        json.dumps(report, indent=2, ensure_ascii=False)
        if args.format == "json"
        else render_markdown(report)
    )
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
