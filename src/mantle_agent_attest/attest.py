"""Merkle attestation core. No web3 import here — keep it cheap to
import in a test/CI/no-rpc context. Network bits live in `onchain.py`."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Iterable, Sequence


# `eth_account` is only needed for the signing helpers (`sign_root`,
# `verify_signature`, `build_attestation`). The Merkle core
# (`canonical_event_hash`, `merkle_root`, `merkle_proof`,
# `verify_inclusion`) is pure stdlib, so we import `eth_account` lazily.
# That keeps the module importable in a test/CI/no-RPC context that only
# exercises the offline Merkle helpers, as the package docstring promises.
def _require_eth_account() -> tuple[type, "object"]:
    """Import `eth_account` on demand, raising a friendly error if missing.

    Returns the ``Account`` class and the ``encode_defunct`` callable."""
    try:
        from eth_account import Account
        from eth_account.messages import encode_defunct
    except ImportError as e:  # pragma: no cover - import guard
        raise ImportError(
            "eth_account is required for signing/verification. Install the "
            'base package which depends on it: pip install mantle-agent-attest'
        ) from e
    return Account, encode_defunct


# ---- canonical event hashing ---------------------------------------------


def canonical_event_hash(event: dict) -> bytes:
    """Stable sha256 of a single audit event.

    JSON-encode with sorted keys + no whitespace so two runs over the same
    event always produce the same hash. Returns 32 bytes (a bytes32 in
    EVM-land)."""
    blob = json.dumps(event, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).digest()


# ---- Merkle helpers -------------------------------------------------------


def _hash_pair(a: bytes, b: bytes) -> bytes:
    """Standard sorted-pair Merkle parent. Sorting before hashing keeps
    the proof representation symmetric (no left/right flag needed)."""
    lo, hi = (a, b) if a <= b else (b, a)
    return hashlib.sha256(lo + hi).digest()


def merkle_root(leaves: Sequence[bytes]) -> bytes:
    """Compute the Merkle root over a list of bytes32 leaves.

    An empty list returns 32 zero bytes (the conventional empty root).
    Single leaf returns itself. Otherwise pairs up; odd leaves get
    duplicated up to the next level."""
    if not leaves:
        return b"\x00" * 32

    level = list(leaves)
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])  # duplicate the last to make even
        level = [_hash_pair(level[i], level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]


def merkle_proof(leaves: Sequence[bytes], index: int) -> list[bytes]:
    """Sibling list needed to recompute the root from `leaves[index]`."""
    if not leaves:
        raise ValueError("empty leaves")
    if index < 0 or index >= len(leaves):
        raise IndexError("index out of range")

    proof: list[bytes] = []
    level = list(leaves)
    idx = index
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        sibling_idx = idx ^ 1
        proof.append(level[sibling_idx])
        level = [_hash_pair(level[i], level[i + 1]) for i in range(0, len(level), 2)]
        idx //= 2
    return proof


def verify_inclusion(event: dict, proof: Sequence[bytes], root: bytes) -> bool:
    """Recompute the root from `event` + sibling proof; compare bytes."""
    h = canonical_event_hash(event)
    for sib in proof:
        h = _hash_pair(h, sib)
    return h == root


# ---- signing --------------------------------------------------------------


def sign_root(root: bytes, *, signer_key: str) -> str:
    """Sign a 32-byte Merkle root with an EVM private key. Returns the
    0x-prefixed signature as a hex string. The signed payload is the
    raw root bytes wrapped with the standard Ethereum personal-sign
    prefix, so the on-chain `Registry` contract can verify with
    `ecrecover(prefix||root)`."""
    if len(root) != 32:
        raise ValueError("root must be 32 bytes")
    Account, encode_defunct = _require_eth_account()
    msg = encode_defunct(primitive=root)
    sig = Account.sign_message(msg, private_key=signer_key)
    return sig.signature.hex()


def verify_signature(root: bytes, signature: str, expected_address: str) -> bool:
    """Recover the signer address from a signature over a Merkle root
    and check it matches the expected address."""
    if len(root) != 32:
        raise ValueError("root must be 32 bytes")
    Account, encode_defunct = _require_eth_account()
    msg = encode_defunct(primitive=root)
    recovered = Account.recover_message(msg, signature=signature)
    return recovered.lower() == expected_address.lower()


# ---- top-level Attestation -----------------------------------------------


@dataclass
class Attestation:
    """One signed Merkle commitment over an agent run.

    `root` is the bytes32 Merkle root over `canonical_event_hash` of
    each event. `signature` is a personal-sign over the root. `signer`
    is the EVM address that produced the signature.

    `leaves` keeps the per-event hashes so callers can later build an
    inclusion proof for any event without re-hashing the whole log."""

    run_id: str
    signer: str
    root: bytes
    signature: str
    n_events: int
    leaves: list[bytes] = field(default_factory=list)

    @property
    def root_hex(self) -> str:
        return "0x" + self.root.hex()

    def proof_for(self, index: int) -> list[bytes]:
        return merkle_proof(self.leaves, index)

    def to_json(self) -> str:
        """Serialize without `leaves` so the on-the-wire payload stays small."""
        payload = asdict(self)
        payload["root"] = self.root_hex
        payload.pop("leaves", None)
        return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def build_attestation(
    events: Iterable[dict],
    *,
    run_id: str,
    signer_key: str,
) -> Attestation:
    """End-to-end: hash each event, Merkle-root them, sign the root."""
    Account, _ = _require_eth_account()
    leaves = [canonical_event_hash(e) for e in events]
    root = merkle_root(leaves)
    sig = sign_root(root, signer_key=signer_key)
    addr = Account.from_key(signer_key).address
    return Attestation(
        run_id=run_id,
        signer=addr,
        root=root,
        signature=sig,
        n_events=len(leaves),
        leaves=leaves,
    )
