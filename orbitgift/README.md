# OrbitGift 🎁

**Gift cards on Stellar claimable balances** — built for *Stellar Hacks: Full Orbit*.

Send XLM or USDC as a gift the recipient can claim any time before expiry.
If they never claim, you reclaim it automatically after expiry. The Stellar
ledger itself escrows the funds: no server, no custodian, nothing to lose.

## Why

Tipping creators, family remittances, event prizes and bonuses all share one
problem: the recipient may not have a funded account yet, and senders fear
sending money into the void. OrbitGift solves both — the gift waits safely
on-ledger, claimable by exactly one address, refundable to exactly the sender.

## How it works

`create_claimable_balance` with two claimants:

| Claimant | Predicate |
|---|---|
| Recipient | `before_absolute_time(expiry)` |
| Sender | `not(before_absolute_time(expiry))` |

## Quick start (testnet)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
export ORBITGIFT_SECRET=S...          # sender secret, env only — never argv
.venv/bin/python -m orbitgift.cli fund  G...RECIPIENT
.venv/bin/python -m orbitgift.cli create G...RECIPIENT 25 --expiry-hours 720
.venv/bin/python -m orbitgift.cli list  G...RECIPIENT
# recipient side:
export ORBITGIFT_SECRET=S...RECIPIENT
.venv/bin/python -m orbitgift.cli claim <balance_id>
```

USDC (or any issued asset): add a trustline first, then
`create G... 10 --asset USDC:G...ISSUER`.

## Web checker

Open `web/index.html` — read-only Horizon lookup of claimable gifts for any
address. It never asks for a secret key.

## Tests

```bash
.venv/bin/python -m unittest discover -s tests -v
```

## Security

- Secrets only via `ORBITGIFT_SECRET` environment variable.
- Strict validation: addresses (StrKey), amounts (≤7 dp, int64 stroop ceiling),
  asset codes/issuers, future expiry, recipient ≠ sender.
- Testnet by default; `--network public` is explicit opt-in.

## Evidence

Live testnet create + claim transactions are recorded in `evidence.json`
with explorer links.

MIT © AMMNESIA STUDIO
