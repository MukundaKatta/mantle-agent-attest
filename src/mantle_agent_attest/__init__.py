"""mantle-agent-attest - verifiable agent attestations on Mantle.

Hash an agent's audit log (e.g. JSONL from birddog or agentleash) into
a Merkle root, sign it with an EVM key, and post the (root, sig) pair
to a tiny on-chain registry on Mantle L2. Anyone can later prove that
a single event belongs to a signed run by handing the verifier the
event + the Merkle path.

Designed as a small, dependency-light core:

  - Merkle helpers (sha256-keccak compatible bytes32 leaves)
  - Sign / verify a root with an Ethereum account
  - Optional on-chain submit/lookup via web3 (behind the `onchain` extra)
  - Pairs naturally with birddog and agentleash audit logs

Example:

    from mantle_agent_attest import build_attestation, verify_inclusion

    events = [json.loads(line) for line in open("runs/scrape.jsonl")]
    att = build_attestation(events, signer_key="0x...")
    # post att.root + att.signature on-chain (see examples/submit_attestation.py)

    # later, given a single event + its Merkle proof:
    ok = verify_inclusion(event, proof, att.root)
"""

from __future__ import annotations

from .attest import (
    Attestation,
    build_attestation,
    canonical_event_hash,
    merkle_proof,
    merkle_root,
    sign_root,
    verify_inclusion,
    verify_signature,
)

__all__ = [
    "Attestation",
    "build_attestation",
    "canonical_event_hash",
    "merkle_proof",
    "merkle_root",
    "sign_root",
    "verify_inclusion",
    "verify_signature",
]

__version__ = "0.1.0"
