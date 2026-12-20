# Metagraph Preflight

**Track:** 2026 Bittensor Global Hackathon — Track 2, Developer Tools & Infrastructure

Metagraph Preflight is a zero-dependency, read-only CLI that turns a Bittensor
metagraph snapshot into an explainable subnet-health report. It helps subnet
owners, validators, and miners spot concentration, inactivity, duplicated
infrastructure, stale neurons, and snapshot drift before those signals become
consensus or incentive problems.

It never asks for a wallet, seed phrase, API key, or signing permission. The
core analyzer works offline from JSON exports. An optional adapter can read a
public metagraph through Taoswap's no-key API.

## Why this exists

Explorers show raw metagraph fields. Operators still have to answer harder
questions manually:

- Is stake concentrated in a small set of UIDs?
- Are incentives saturating into a tiny top decile?
- Are multiple UIDs sharing a coldkey or axon endpoint?
- Which neurons look stale at the snapshot block?
- What changed since the previous snapshot?

Metagraph Preflight answers those questions with evidence, severity, and a
recommended next check. It explicitly treats signals as triage—not proof of
collusion or abuse.

## Quick start

No installation or third-party package is required. Python 3.10+ is enough.

```bash
python3 metagraph_preflight.py \
  --input sample-metagraph.json \
  --compare sample-metagraph-previous.json \
  --current-block 1000000
```

JSON output for CI or another tool:

```bash
python3 metagraph_preflight.py \
  --input sample-metagraph.json \
  --format json
```

Optional public read-only fetch (no account or API key):

```bash
python3 metagraph_preflight.py --fetch-netuid 1
```

> The offline analyzer and synthetic demo are tested. The optional live
> adapter still needs a final live-schema check before hackathon submission;
> if the upstream schema changes, exported JSON remains supported.

## Input formats

The normalizer accepts common shapes:

- `{"neurons": [{...}, {...}]}`
- `{"metagraph": [{...}, {...}]}`
- a top-level list of neuron objects
- columnar exports such as `{"uids": [...], "stake": [...]}`
- common aliases including `S`, `I`, `E`, `T`, `C`, `validatorPermit`, and
  nested `hotkey.ss58` / `coldkey.ss58`

## Checks

- active-neuron ratio
- stake HHI, top-5 share, and Gini coefficient
- incentive HHI and top-decile share
- emission HHI
- zero-incentive miner ratio
- shared coldkeys and axon endpoints
- stale `last_update` values relative to a supplied block
- UID churn and stake/incentive drift between two snapshots

## Tests

```bash
python3 -m unittest -v
```

## Safety model

- Read-only: no transaction signing or chain writes.
- No secrets: no wallet, seed phrase, private key, or API key.
- Offline-first: judges can verify the core without network access.
- Honest evidence: synthetic sample data is labeled synthetic.
- No accusation engine: findings recommend investigation, not punishment.

## Demo

An 86-second demo video walks through the real CLI output on the labeled
synthetic sample (health score 48/100, evidence-backed findings, snapshot
drift). Script and timestamps: [docs/DEMO-SCRIPT.md](docs/DEMO-SCRIPT.md).

## Roadmap before final submission

1. Verify the live Taoswap metagraph schema and record a dated real snapshot.
2. Add a btcli/SDK export recipe using the current Bittensor SDK.
3. Add HTML report output.
4. Add configurable thresholds per subnet.

## License

MIT — see [LICENSE](LICENSE).
