"""Standard-library `unittest` tests for the signing + end-to-end
attestation helpers.

These require ``eth_account`` (a base dependency of the package). When it
is not installed -- for example on a bare Python install used only to
exercise the offline Merkle core -- the whole module is skipped instead of
erroring, so ``python3 -m unittest discover -s tests`` stays green either
way.

Run with::

    python3 -m unittest discover -s tests
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import unittest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

ETH_ACCOUNT_AVAILABLE = importlib.util.find_spec("eth_account") is not None

# Deterministic test key -- NEVER use this on a real network.
TEST_KEY = "0x" + "11" * 32


@unittest.skipUnless(ETH_ACCOUNT_AVAILABLE, "eth_account not installed")
class SigningTests(unittest.TestCase):
    def setUp(self) -> None:
        from eth_account import Account

        self.account = Account
        self.address = Account.from_key(TEST_KEY).address

    def test_sign_and_verify_round_trip(self) -> None:
        from mantle_agent_attest import sign_root, verify_signature

        root = b"\x42" * 32
        sig = sign_root(root, signer_key=TEST_KEY)
        self.assertTrue(verify_signature(root, sig, self.address))

    def test_verify_rejects_wrong_address(self) -> None:
        from mantle_agent_attest import sign_root, verify_signature

        other = self.account.from_key("0x" + "22" * 32).address
        root = b"\x42" * 32
        sig = sign_root(root, signer_key=TEST_KEY)
        self.assertFalse(verify_signature(root, sig, other))

    def test_verify_is_case_insensitive_on_address(self) -> None:
        from mantle_agent_attest import sign_root, verify_signature

        root = b"\x42" * 32
        sig = sign_root(root, signer_key=TEST_KEY)
        self.assertTrue(verify_signature(root, sig, self.address.lower()))

    def test_sign_root_rejects_bad_size(self) -> None:
        from mantle_agent_attest import sign_root

        with self.assertRaises(ValueError):
            sign_root(b"\x42" * 31, signer_key=TEST_KEY)

    def test_verify_signature_rejects_bad_root_size(self) -> None:
        from mantle_agent_attest import sign_root, verify_signature

        sig = sign_root(b"\x42" * 32, signer_key=TEST_KEY)
        with self.assertRaises(ValueError):
            verify_signature(b"\x42" * 31, sig, self.address)


@unittest.skipUnless(ETH_ACCOUNT_AVAILABLE, "eth_account not installed")
class BuildAttestationTests(unittest.TestCase):
    def setUp(self) -> None:
        from eth_account import Account

        self.address = Account.from_key(TEST_KEY).address
        self.events = [
            {"kind": "session_open", "session_id": "s1"},
            {"kind": "fetch_ok", "url": "https://example.com", "bytes": 1234},
            {"kind": "fetch_ok", "url": "https://example.com/2", "bytes": 56},
            {"kind": "domain_denied", "url": "https://evil.example"},
            {"kind": "session_close", "session_id": "s1"},
        ]

    def test_build_attestation_end_to_end(self) -> None:
        from mantle_agent_attest import build_attestation, verify_signature

        att = build_attestation(
            self.events, run_id="scrape-2026-05-20", signer_key=TEST_KEY
        )
        self.assertEqual(att.signer, self.address)
        self.assertEqual(att.n_events, len(self.events))
        self.assertEqual(len(att.root), 32)
        self.assertTrue(verify_signature(att.root, att.signature, self.address))

    def test_proof_for_every_event_verifies(self) -> None:
        from mantle_agent_attest import build_attestation, verify_inclusion

        att = build_attestation(self.events, run_id="r", signer_key=TEST_KEY)
        for i, event in enumerate(self.events):
            proof = att.proof_for(i)
            self.assertTrue(verify_inclusion(event, proof, att.root))

    def test_root_hex_is_0x_prefixed_bytes32(self) -> None:
        from mantle_agent_attest import build_attestation

        att = build_attestation([{"i": 0}], run_id="x", signer_key=TEST_KEY)
        self.assertTrue(att.root_hex.startswith("0x"))
        self.assertEqual(len(att.root_hex), 66)  # "0x" + 64 hex chars

    def test_to_json_drops_leaves_and_keeps_root_hex(self) -> None:
        from mantle_agent_attest import build_attestation

        att = build_attestation([{"i": 0}], run_id="x", signer_key=TEST_KEY)
        payload = json.loads(att.to_json())
        self.assertNotIn("leaves", payload)
        self.assertTrue(payload["root"].startswith("0x"))
        self.assertEqual(payload["n_events"], 1)
        self.assertEqual(payload["run_id"], "x")


if __name__ == "__main__":
    unittest.main()
