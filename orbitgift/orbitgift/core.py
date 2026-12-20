"""OrbitGift core: gift cards as Stellar claimable balances.

A gift is a claimable balance with two claimants:
  * the recipient, who may claim before the expiry time, and
  * the sender, who may reclaim (refund) only after expiry.
The ledger itself escrows the funds — no server, no custodian.
Secrets are read from environment variables only, never from argv.
"""
from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from stellar_sdk import (
    Asset,
    Claimant,
    ClaimPredicate,
    Keypair,
    Network,
    Server,
    StrKey,
    TransactionBuilder,
)

HORIZON_TESTNET = "https://horizon-testnet.stellar.org"
HORIZON_PUBLIC = "https://horizon.stellar.org"
FRIENDBOT = "https://friendbot.stellar.org"
STROOPS = Decimal(10_000_000)
MAX_AMOUNT = Decimal("922337203685.4775807")  # int64 stroops ceiling


class GiftError(ValueError):
    pass


def validate_address(address: str, label: str = "address") -> str:
    if not isinstance(address, str) or not StrKey.is_valid_ed25519_public_key(address.strip()):
        raise GiftError(f"invalid Stellar {label}: {address!r}")
    return address.strip()


def validate_amount(amount: str) -> Decimal:
    try:
        value = Decimal(str(amount))
    except InvalidOperation as exc:
        raise GiftError(f"invalid amount: {amount!r}") from exc
    if value <= 0:
        raise GiftError("amount must be positive")
    if value > MAX_AMOUNT:
        raise GiftError("amount exceeds Stellar maximum")
    if (value * STROOPS) != (value * STROOPS).to_integral_value():
        raise GiftError("amount has more than 7 decimal places (below 1 stroop)")
    return value.normalize()


def parse_asset(spec: str) -> Asset:
    """'XLM' or 'CODE:GISSUER...' (e.g. testnet USDC)."""
    spec = (spec or "XLM").strip()
    if spec.upper() in ("XLM", "NATIVE"):
        return Asset.native()
    if ":" not in spec:
        raise GiftError("asset must be XLM or CODE:ISSUER")
    code, issuer = spec.split(":", 1)
    if not re.fullmatch(r"[A-Za-z0-9]{1,12}", code):
        raise GiftError(f"invalid asset code: {code!r}")
    validate_address(issuer, "asset issuer")
    return Asset(code, issuer)


def asset_label(asset: Asset) -> str:
    return "XLM" if asset.is_native() else f"{asset.code}:{asset.issuer}"


def build_claimants(recipient: str, sender: str, expiry_unix: int) -> list[Claimant]:
    if expiry_unix <= int(time.time()):
        raise GiftError("expiry must be in the future")
    return [
        Claimant(recipient, ClaimPredicate.predicate_before_absolute_time(expiry_unix)),
        Claimant(sender, ClaimPredicate.predicate_not(
            ClaimPredicate.predicate_before_absolute_time(expiry_unix))),
    ]


@dataclass
class OrbitGift:
    network: str = "testnet"

    def __post_init__(self):
        if self.network not in ("testnet", "public"):
            raise GiftError("network must be testnet or public")
        self.server = Server(HORIZON_TESTNET if self.network == "testnet" else HORIZON_PUBLIC)
        self.passphrase = (Network.TESTNET_NETWORK_PASSPHRASE if self.network == "testnet"
                           else Network.PUBLIC_NETWORK_PASSPHRASE)

    # -- helpers ---------------------------------------------------------
    def _keypair_from_env(self, var: str) -> Keypair:
        secret = os.environ.get(var, "").strip()
        if not secret:
            raise GiftError(f"set {var} in the environment (never pass secrets on argv)")
        try:
            return Keypair.from_secret(secret)
        except Exception as exc:
            raise GiftError(f"{var} does not contain a valid Stellar secret") from exc

    def _submit(self, keypair: Keypair, build) -> dict:
        account = self.server.load_account(keypair.public_key)
        tx = build(TransactionBuilder(account, self.passphrase, base_fee=100))
        tx.sign(keypair)
        return self.server.submit_transaction(tx)

    # -- read ------------------------------------------------------------
    def balances(self, address: str) -> list[dict]:
        validate_address(address)
        acct = self.server.accounts().account_id(address).call()
        return acct["balances"]

    def list_gifts(self, address: str) -> list[dict]:
        validate_address(address)
        page = (self.server.claimable_balances().for_claimant(address)
                .limit(50).order(desc=True).call())
        return page["_embedded"]["records"]

    def fund_testnet(self, address: str) -> dict:
        if self.network != "testnet":
            raise GiftError("friendbot funding is testnet-only")
        validate_address(address)
        import urllib.request, json
        last = None
        for attempt in range(5):
            try:
                req = urllib.request.Request(
                    f"{FRIENDBOT}/?addr={address}",
                    headers={"User-Agent": "OrbitGift/1.0"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    return json.load(r)
            except Exception as exc:  # friendbot is occasionally flaky
                last = exc
                time.sleep(2 * (attempt + 1))
        raise GiftError(f"friendbot funding failed: {last}")

    # -- write -----------------------------------------------------------
    def create_gift(self, recipient: str, amount: str, asset_spec: str = "XLM",
                    expiry_hours: float = 24 * 30, secret_env: str = "ORBITGIFT_SECRET") -> dict:
        validate_address(recipient, "recipient")
        value = validate_amount(amount)
        asset = parse_asset(asset_spec)
        if expiry_hours <= 0:
            raise GiftError("expiry_hours must be positive")
        expiry = int(time.time() + expiry_hours * 3600)
        kp = self._keypair_from_env(secret_env)
        if kp.public_key == recipient:
            raise GiftError("recipient must differ from sender")
        claimants = build_claimants(recipient, kp.public_key, expiry)
        resp = self._submit(kp, lambda b: b.append_create_claimable_balance_op(
            asset=asset, amount=str(value), claimants=claimants).set_timeout(180).build())
        balance_id = None
        for op in self.server.operations().for_transaction(resp["hash"]).call()["_embedded"]["records"]:
            balance_id = op.get("balance_id") or balance_id
        if not balance_id:  # Horizon op record may omit it; look it up live
            for rec in self.list_gifts(recipient):
                if rec.get("sponsor") == kp.public_key and Decimal(rec["amount"]) == value:
                    balance_id = rec["id"]
                    break
        return {"tx_hash": resp["hash"], "balance_id": balance_id,
                "recipient": recipient, "amount": str(value),
                "asset": asset_label(asset), "expiry_unix": expiry}

    def claim_gift(self, balance_id: str, secret_env: str = "ORBITGIFT_SECRET") -> dict:
        if not re.fullmatch(r"[0-9a-fA-F]{72}", balance_id or ""):
            raise GiftError("balance_id must be 72 hex characters")
        kp = self._keypair_from_env(secret_env)
        resp = self._submit(kp, lambda b: b.append_claim_claimable_balance_op(
            balance_id=balance_id).set_timeout(180).build())
        return {"tx_hash": resp["hash"], "balance_id": balance_id, "claimer": kp.public_key}

    def ensure_trustline(self, asset_spec: str, secret_env: str = "ORBITGIFT_SECRET") -> dict:
        asset = parse_asset(asset_spec)
        if asset.is_native():
            raise GiftError("XLM needs no trustline")
        kp = self._keypair_from_env(secret_env)
        resp = self._submit(kp, lambda b: b.append_change_trust_op(
            asset=asset).set_timeout(180).build())
        return {"tx_hash": resp["hash"], "asset": asset_label(asset)}
