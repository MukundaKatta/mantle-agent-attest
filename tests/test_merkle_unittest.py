"""Standard-library `unittest` tests for the offline Merkle + canonical
hashing core.

These tests deliberately avoid any third-party dependency so they run on a
bare Python install (no ``eth_account``, no ``pytest``). They exercise the
pure-stdlib half of the library, which is now importable on its own because
``eth_account`` is imported lazily by the signing helpers.

Run with::

    python3 -m unittest discover -s tests

Signing-specific behaviour is covered separately in
``test_signing_unittest.py``, which is skipped automatically when
``eth_account`` is not installed.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import unittest

# Make ``src/`` importable when running straight from a checkout without an
# editable install. This keeps ``python3 -m unittest discover -s tests``
# working in CI before ``pip install`` has run.
_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from mantle_agent_attest import (  # noqa: E402
    canonical_event_hash,
    merkle_proof,
    merkle_root,
    verify_inclusion,
)

ETH_ACCOUNT_AVAILABLE = importlib.util.find_spec("eth_account") is not None


class CanonicalHashTests(unittest.TestCase):
    def test_hash_is_32_bytes(self) -> None:
        self.assertEqual(len(canonical_event_hash({"x": 1})), 32)

    def test_hash_is_stable_under_key_reorder(self) -> None:
        a = canonical_event_hash({"x": 1, "y": 2})
        b = canonical_event_hash({"y": 2, "x": 1})
        self.assertEqual(a, b)

    def test_hash_changes_on_value_change(self) -> None:
        self.assertNotEqual(
            canonical_event_hash({"x": 1}),
            canonical_event_hash({"x": 2}),
        )

    def test_hash_matches_documented_sha256_encoding(self) -> None:
        event = {"b": 2, "a": 1}
        expected = hashlib.sha256(
            json.dumps(event, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).digest()
        self.assertEqual(canonical_event_hash(event), expected)


class MerkleRootTests(unittest.TestCase):
    def test_empty_root_is_zero_bytes32(self) -> None:
        self.assertEqual(merkle_root([]), b"\x00" * 32)

    def test_single_leaf_is_itself(self) -> None:
        leaf = b"\x11" * 32
        self.assertEqual(merkle_root([leaf]), leaf)

    def test_two_leaves_is_sorted_pair(self) -> None:
        a = b"\x11" * 32
        b = b"\x22" * 32
        expected = hashlib.sha256(a + b).digest()
        self.assertEqual(merkle_root([a, b]), expected)
        # Sorted-pair hashing means leaf order does not change the root.
        self.assertEqual(merkle_root([b, a]), expected)

    def test_odd_leaf_count_duplicates_last(self) -> None:
        # Three leaves: the last is duplicated to make the level even.
        a, b, c = (b"\x01" * 32, b"\x02" * 32, b"\x03" * 32)
        left = hashlib.sha256(a + b).digest()  # a < b
        right = hashlib.sha256(c + c).digest()  # c duplicated
        lo, hi = (left, right) if left <= right else (right, left)
        expected = hashlib.sha256(lo + hi).digest()
        self.assertEqual(merkle_root([a, b, c]), expected)

    def test_root_is_deterministic(self) -> None:
        leaves = [canonical_event_hash({"i": i}) for i in range(5)]
        self.assertEqual(merkle_root(leaves), merkle_root(list(leaves)))


class MerkleProofTests(unittest.TestCase):
    def test_proof_round_trip_for_every_event(self) -> None:
        for count in (1, 2, 3, 4, 7, 8, 9):
            events = [{"i": i, "kind": "fetch_ok"} for i in range(count)]
            leaves = [canonical_event_hash(e) for e in events]
            root = merkle_root(leaves)
            for i, e in enumerate(events):
                proof = merkle_proof(leaves, i)
                self.assertTrue(
                    verify_inclusion(e, proof, root),
                    msg=f"inclusion failed for count={count} index={i}",
                )

    def test_single_leaf_proof_is_empty(self) -> None:
        events = [{"only": True}]
        leaves = [canonical_event_hash(e) for e in events]
        root = merkle_root(leaves)
        proof = merkle_proof(leaves, 0)
        self.assertEqual(proof, [])
        self.assertTrue(verify_inclusion(events[0], proof, root))

    def test_inclusion_fails_on_tampered_event(self) -> None:
        events = [{"i": i} for i in range(4)]
        leaves = [canonical_event_hash(e) for e in events]
        root = merkle_root(leaves)
        proof = merkle_proof(leaves, 1)
        self.assertFalse(verify_inclusion({"i": 999}, proof, root))

    def test_inclusion_fails_with_wrong_index_proof(self) -> None:
        events = [{"i": i} for i in range(4)]
        leaves = [canonical_event_hash(e) for e in events]
        root = merkle_root(leaves)
        # Proof for index 0 should not validate event at index 2.
        proof = merkle_proof(leaves, 0)
        self.assertFalse(verify_inclusion(events[2], proof, root))

    def test_proof_index_out_of_range_raises(self) -> None:
        leaves = [canonical_event_hash({"i": 0})]
        with self.assertRaises(IndexError):
            merkle_proof(leaves, 5)
        with self.assertRaises(IndexError):
            merkle_proof(leaves, -1)

    def test_proof_on_empty_leaves_raises(self) -> None:
        with self.assertRaises(ValueError):
            merkle_proof([], 0)


class LazyImportTests(unittest.TestCase):
    """The Merkle core must import even when ``eth_account`` is absent."""

    def test_signing_helpers_are_importable(self) -> None:
        # The functions exist as module attributes regardless of whether
        # ``eth_account`` is installed; only *calling* them needs the dep.
        from mantle_agent_attest import sign_root, verify_signature

        self.assertTrue(callable(sign_root))
        self.assertTrue(callable(verify_signature))

    def test_sign_root_validates_size_before_touching_eth_account(self) -> None:
        from mantle_agent_attest import sign_root

        # A bad root size must raise ``ValueError`` even with no signing dep.
        with self.assertRaises(ValueError):
            sign_root(b"\x00" * 31, signer_key="0x" + "11" * 32)

    @unittest.skipIf(
        ETH_ACCOUNT_AVAILABLE,
        "eth_account installed: lazy-import error path not exercised",
    )
    def test_sign_root_raises_friendly_error_without_eth_account(self) -> None:
        from mantle_agent_attest import sign_root

        with self.assertRaises(ImportError):
            sign_root(b"\x00" * 32, signer_key="0x" + "11" * 32)


if __name__ == "__main__":
    unittest.main()
