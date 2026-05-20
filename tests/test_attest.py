"""Tests for the Merkle + signing core. No RPC, no Mantle required."""

from __future__ import annotations

import json

import pytest
from eth_account import Account

from mantle_agent_attest import (
    Attestation,
    build_attestation,
    canonical_event_hash,
    merkle_proof,
    merkle_root,
    sign_root,
    verify_inclusion,
    verify_signature,
)


# ---- canonical hashing ----------------------------------------------------


def test_canonical_event_hash_is_stable_under_key_reorder():
    a = canonical_event_hash({"x": 1, "y": 2})
    b = canonical_event_hash({"y": 2, "x": 1})
    assert a == b
    assert len(a) == 32


def test_canonical_event_hash_changes_on_value_change():
    a = canonical_event_hash({"x": 1})
    b = canonical_event_hash({"x": 2})
    assert a != b


# ---- merkle -------------------------------------------------------------


def test_merkle_root_empty():
    assert merkle_root([]) == b"\x00" * 32


def test_merkle_root_single_leaf_is_itself():
    leaf = b"\x11" * 32
    assert merkle_root([leaf]) == leaf


def test_merkle_root_two_leaves_is_sorted_pair():
    a = b"\x11" * 32
    b = b"\x22" * 32
    import hashlib
    expected = hashlib.sha256(a + b).digest()
    assert merkle_root([a, b]) == expected
    # Order-independence (sorted pair):
    assert merkle_root([b, a]) == expected


def test_merkle_proof_round_trip_for_every_event():
    events = [{"i": i, "kind": "fetch_ok"} for i in range(7)]
    leaves = [canonical_event_hash(e) for e in events]
    root = merkle_root(leaves)
    for i, e in enumerate(events):
        proof = merkle_proof(leaves, i)
        assert verify_inclusion(e, proof, root)


def test_inclusion_fails_on_tampered_event():
    events = [{"i": i} for i in range(4)]
    leaves = [canonical_event_hash(e) for e in events]
    root = merkle_root(leaves)
    proof = merkle_proof(leaves, 1)
    tampered = {"i": 999}
    assert not verify_inclusion(tampered, proof, root)


def test_proof_index_oob_raises():
    leaves = [canonical_event_hash({"i": 0})]
    with pytest.raises(IndexError):
        merkle_proof(leaves, 5)


# ---- signing ------------------------------------------------------------


@pytest.fixture
def signer():
    # deterministic test key — never use this on mainnet
    pk = "0x" + "11" * 32
    return pk, Account.from_key(pk).address


def test_sign_and_verify_root(signer):
    pk, addr = signer
    root = b"\x42" * 32
    sig = sign_root(root, signer_key=pk)
    assert sig.startswith("0x") or len(sig) == 130
    assert verify_signature(root, sig, addr)


def test_verify_rejects_wrong_address(signer):
    pk, _ = signer
    other = Account.from_key("0x" + "22" * 32).address
    root = b"\x42" * 32
    sig = sign_root(root, signer_key=pk)
    assert not verify_signature(root, sig, other)


def test_sign_root_rejects_bad_size(signer):
    pk, _ = signer
    with pytest.raises(ValueError):
        sign_root(b"\x42" * 31, signer_key=pk)


# ---- end-to-end attestation ---------------------------------------------


def test_build_attestation_end_to_end(signer):
    pk, addr = signer
    events = [
        {"kind": "session_open", "session_id": "s1"},
        {"kind": "fetch_ok", "url": "https://example.com", "bytes": 1234},
        {"kind": "fetch_ok", "url": "https://example.com/2", "bytes": 56},
        {"kind": "domain_denied", "url": "https://evil.example"},
        {"kind": "session_close", "session_id": "s1"},
    ]
    att = build_attestation(events, run_id="scrape-2026-05-20", signer_key=pk)

    assert att.signer == addr
    assert att.n_events == len(events)
    assert len(att.root) == 32
    assert verify_signature(att.root, att.signature, addr)

    # inclusion proofs work for any event in the run
    for i, e in enumerate(events):
        proof = att.proof_for(i)
        assert verify_inclusion(e, proof, att.root)


def test_attestation_to_json_drops_leaves(signer):
    pk, _ = signer
    att = build_attestation([{"i": 0}], run_id="x", signer_key=pk)
    payload = json.loads(att.to_json())
    assert "leaves" not in payload
    assert payload["root"].startswith("0x")
    assert payload["n_events"] == 1
