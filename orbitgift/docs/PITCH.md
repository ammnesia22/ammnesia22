# OrbitGift — pitch

**Problem.** Sending crypto gifts is scary: wrong address, unfunded account,
or a recipient who never shows up means money stuck or lost.

**Solution.** OrbitGift wraps Stellar claimable balances into gift cards.
Recipient claims before expiry; sender auto-refunds after. The ledger is the
escrow — zero custody, zero servers holding funds.

**Market.** Creator tips, family remittances, event prizes, employee bonuses,
game rewards — anywhere "send now, claim later, refund if ignored" fits.

**Built.** Python library + CLI (create/claim/list/balance/fund/trust),
XLM + issued assets (USDC) with trustline helper, read-only web checker,
unit tests, live testnet evidence (create + claim, exact balance deltas).

**Roadmap.** Wallet-connect web app (Freighter), gift links with QR,
scheduled/recurring gifts, mainnet launch.
