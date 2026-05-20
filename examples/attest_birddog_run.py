"""End-to-end demo: take a birddog JSONL audit log, hash it into a
Merkle root, sign it with a fresh test key, and verify an inclusion
proof for one event.

This does NOT touch Mantle by default — it shows the offline shape of
the attestation so you can run it without a wallet or RPC. To actually
publish on-chain, see `examples/submit_attestation.py`.

Run:

    # generate a fresh birddog audit log first (one-time):
    cd ../birddog && python examples/watchdog_agent.py
    cd -

    python examples/attest_birddog_run.py ../birddog/runs/watchdog.jsonl
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from eth_account import Account

from mantle_agent_attest import build_attestation, verify_inclusion


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl", help="Path to a birddog/agentleash JSONL audit log")
    ap.add_argument("--run-id", default="demo-run")
    args = ap.parse_args()

    path = Path(args.jsonl)
    events = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    print(f"loaded {len(events)} events from {path}")

    # deterministic test key for the demo — DO NOT use this on mainnet.
    test_key = "0x" + "ab" * 32
    addr = Account.from_key(test_key).address
    print(f"signer (test key): {addr}")

    att = build_attestation(events, run_id=args.run_id, signer_key=test_key)
    print(f"\nattestation:")
    print(f"  run_id   = {att.run_id}")
    print(f"  signer   = {att.signer}")
    print(f"  n_events = {att.n_events}")
    print(f"  root     = {att.root_hex}")
    print(f"  sig      = 0x{att.signature.removeprefix('0x')[:32]}...")

    # Pick one event to prove inclusion for.
    target_idx = min(1, len(events) - 1)
    proof = att.proof_for(target_idx)
    target = events[target_idx]
    ok = verify_inclusion(target, proof, att.root)
    print(f"\ninclusion proof for event #{target_idx}:")
    print(f"  proof length = {len(proof)} sibling hashes")
    print(f"  verifies?    = {ok}")
    print(f"  event        = {json.dumps(target, separators=(',', ':'))[:120]}...")

    print(f"\non-the-wire payload (root + sig only):")
    print(f"  {att.to_json()}")


if __name__ == "__main__":
    main()
