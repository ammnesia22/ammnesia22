"""OrbitGift CLI. Secrets via ORBITGIFT_SECRET env var only."""
import argparse, json, sys
from .core import OrbitGift, GiftError


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="orbitgift", description=__doc__)
    p.add_argument("--network", choices=["testnet", "public"], default="testnet")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create"); c.add_argument("recipient"); c.add_argument("amount")
    c.add_argument("--asset", default="XLM"); c.add_argument("--expiry-hours", type=float, default=720)
    cl = sub.add_parser("claim"); cl.add_argument("balance_id")
    li = sub.add_parser("list"); li.add_argument("address")
    ba = sub.add_parser("balance"); ba.add_argument("address")
    fu = sub.add_parser("fund"); fu.add_argument("address")
    tr = sub.add_parser("trust"); tr.add_argument("asset")
    a = p.parse_args(argv)
    og = OrbitGift(a.network)
    try:
        if a.cmd == "create":
            out = og.create_gift(a.recipient, a.amount, a.asset, a.expiry_hours)
        elif a.cmd == "claim":
            out = og.claim_gift(a.balance_id)
        elif a.cmd == "list":
            out = [{"id": r["id"], "amount": r["amount"], "asset": r["asset"],
                    "sponsor": r.get("sponsor")} for r in og.list_gifts(a.address)]
        elif a.cmd == "balance":
            out = og.balances(a.address)
        elif a.cmd == "fund":
            out = {"funded": a.address, "hash": og.fund_testnet(a.address).get("hash")}
        else:
            out = og.ensure_trustline(a.asset)
    except GiftError as e:
        print(f"error: {e}", file=sys.stderr); return 2
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
