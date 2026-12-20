# Demo video script — Metagraph Preflight (86 seconds)

The demo video shows the real CLI running on the labeled synthetic sample.
No wallet, seed phrase, API key, or paid asset is used.

| Time | On screen | Narration / caption |
|---|---|---|
| 0:00–0:09 | Title + network graphic | "Metagraph Preflight — an explainable, read-only health check for Bittensor subnets. No wallet, no seed phrase, no API key." |
| 0:09–0:21 | Problem cards | "Explorers show raw fields. Operators still guess what matters: concentration, duplication, staleness, drift." |
| 0:21–0:33 | Terminal command | "One command, no install. Python 3.10+ only; nothing is signed and nothing is written to chain." |
| 0:33–0:47 | Health gauge 48/100 + metric bars | "The sample subnet scores 48. Top-5 UIDs hold 95.3% of stake; Gini is 0.70; 80% of neurons are active." |
| 0:47–1:03 | Finding cards with severity | "Every warning carries evidence — stake concentration, shared coldkeys, shared endpoints, stale neurons." |
| 1:03–1:16 | Drift cards + safety bullets | "Snapshot drift shows UID churn and movement. Signals trigger investigation, never proof of collusion." |
| 1:16–1:26 | Closing | "Check the subnet before it checks you. Open source, offline-first, secret-free." |

Reproduce the numbers:

```bash
python3 metagraph_preflight.py \
  --input sample-metagraph.json \
  --compare sample-metagraph-previous.json \
  --current-block 1000000
```

Disclosure: the sample metagraph is synthetic and labeled as such. The
optional live Taoswap adapter still needs a final live-schema check before
submission; the offline analyzer is fully tested.
