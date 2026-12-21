# OrbitGift 🎁

**Gift cards on Stellar claimable balances** — built for *Stellar Hacks: Full Orbit*.

Send XLM or USDC as a gift the recipient can claim any time before expiry.
If they never claim, you reclaim it automatically after expiry. The Stellar
ledger itself escrows the funds: no server, no custodian, nothing to lose.

![OrbitGift web checker](docs/screenshot-web-checker.svg)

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

Live Stellar testnet evidence (25 XLM gift):

- Create transaction: [`d385fc16474465514e2429f7e0250d8ffa6a2f95fc2f111df52d08b77ac354a5`](https://stellar.expert/explorer/testnet/tx/d385fc16474465514e2429f7e0250d8ffa6a2f95fc2f111df52d08b77ac354a5)
- Claim transaction: [`91da35d57f0e021aa8b2ba48de6222a53cb062eb9342cfd5a552f3b150f472d8`](https://stellar.expert/explorer/testnet/tx/91da35d57f0e021aa8b2ba48de6222a53cb062eb9342cfd5a552f3b150f472d8)
- Balance ID: `000000006b4bc712a54545be67a37fbf4a0ca3e042db5f087bae49baed15537a8177f5bd`
- Result: sender decreased by 25 XLM and recipient increased by 25 XLM, minus network fees. Full record: `evidence.json`.

## Market fit

OrbitGift is for creator tips, family remittances, event prizes, employee bonuses, and game rewards where the recipient may not be ready to receive funds immediately. The sender gets an automatic refund path after expiry; the recipient gets a clear claim window. No traction or revenue metrics are claimed yet.

## AI disclosure

AI assisted with code generation, tests, documentation, demo production, and submission preparation. The human owner reviewed the hackathon rules, product scope, and final submission. The implementation uses Stellar claimable balances directly; no custodian or escrow server holds the gift.

MIT © AMMNESIA STUDIO
