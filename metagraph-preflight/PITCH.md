# Metagraph Preflight — Short Pitch

## One-liner

An explainable, read-only health check for Bittensor subnets: paste a
metagraph snapshot, get evidence-backed warnings about concentration,
inactivity, duplicated infrastructure, stale neurons, and drift.

## Problem

Subnet operators can inspect raw metagraph fields, but raw fields do not tell
them what needs attention first. Concentration, Sybil-like duplication, stale
validators, and incentive saturation are easy to miss until emissions or
consensus quality already suffer.

## Solution

Metagraph Preflight normalizes common metagraph JSON exports and produces a
Markdown or JSON report with:

- a transparent health score;
- HHI/Gini/top-share concentration metrics;
- shared coldkey and endpoint detection;
- stale-neuron detection;
- snapshot-to-snapshot drift;
- a recommended next investigation for every finding.

## Why Bittensor

Bittensor's value depends on credible competition among miners and validators.
A neutral preflight tool helps new subnet teams launch with healthier incentive
and validator structure, while existing operators can monitor whether their
market remains open and competitive.

## Differentiation

- **Explainable, not a black-box dashboard:** every warning includes evidence.
- **Read-only and secret-free:** no wallet, signing, seed phrase, or API key.
- **Offline-first:** core analysis is reproducible from exported JSON.
- **CI-friendly:** JSON output can gate subnet releases or validator changes.
- **Careful language:** signals trigger investigation, not false accusations.

## Users and go-to-market

1. New subnet owners preparing testnet/mainnet launch.
2. Validators checking subnet health before committing stake.
3. Miners deciding whether a subnet market is genuinely competitive.
4. Hackathon and accelerator teams reviewing subnet designs.

Initial distribution is open-source GitHub, Bittensor Discord/community
feedback, and a short demo using a dated public snapshot. Future paid value
could come from hosted snapshot history, alerts, and team reports; the core
CLI remains free.

## Current proof

- Working zero-dependency Python prototype.
- Synthetic demo snapshot, clearly labeled.
- Automated tests for signal detection, columnar input, and snapshot drift.
- Generated demo report included.

## Next milestones

1. Verify live public metagraph ingestion and save a dated real snapshot.
2. Add HTML visual report.
3. Add configurable thresholds and CI exit codes.
4. Publish repository + demo video, then submit before the official deadline.
