"""Post a signed attestation on-chain to a deployed
`AgentAttestationRegistry` (typically on Mantle Sepolia, but works on
any EVM L2 you've deployed the contract to).

Requires the [onchain] extra:

    pip install "mantle-agent-attest[onchain]"

Run:

    export MANTLE_REGISTRY=0xYourDeployedRegistry
    export AGENT_KEY=0xYourAgentPrivateKey
    python examples/submit_attestation.py runs/watchdog.jsonl --run-id scrape-2026-05-20
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from mantle_agent_attest import build_attestation
from mantle_agent_attest.onchain import (
    MANTLE_SEPOLIA_CHAIN_ID,
    MANTLE_SEPOLIA_RPC,
    RegistryClient,
)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl", help="Path to a birddog/agentleash JSONL audit log")
    ap.add_argument("--run-id", required=True)
    ap.add_argument(
        "--mainnet", action="store_true",
        help="Publish to Mantle mainnet (default: Sepolia testnet).",
    )
    args = ap.parse_args()

    registry_addr = os.environ.get("MANTLE_REGISTRY")
    agent_key = os.environ.get("AGENT_KEY")
    if not registry_addr or not agent_key:
        print("ERROR: set MANTLE_REGISTRY and AGENT_KEY env vars first.", file=sys.stderr)
        print("  MANTLE_REGISTRY = deployed AgentAttestationRegistry address", file=sys.stderr)
        print("  AGENT_KEY       = 0x-prefixed private key for the signing agent", file=sys.stderr)
        sys.exit(1)

    events = [
        json.loads(line) for line in Path(args.jsonl).read_text().splitlines()
        if line.strip()
    ]
    print(f"loaded {len(events)} events")

    att = build_attestation(events, run_id=args.run_id, signer_key=agent_key)
    print(f"signer:   {att.signer}")
    print(f"root:     {att.root_hex}")
    print(f"runId:    {args.run_id}")

    if args.mainnet:
        from mantle_agent_attest.onchain import (
            MANTLE_MAINNET_CHAIN_ID, MANTLE_MAINNET_RPC,
        )
        rpc, chain = MANTLE_MAINNET_RPC, MANTLE_MAINNET_CHAIN_ID
    else:
        rpc, chain = MANTLE_SEPOLIA_RPC, MANTLE_SEPOLIA_CHAIN_ID

    client = RegistryClient(
        contract_address=registry_addr, rpc_url=rpc, chain_id=chain,
    )
    print(f"rpc:      {rpc} (chain {chain})")
    print()
    print("submitting...")
    tx_hash = client.submit(att, sender_key=agent_key)
    print(f"tx:       {tx_hash}")
    print()
    print("once mined, verify with:")
    print(f"  python -c \"from mantle_agent_attest.onchain import RegistryClient; "
          f"print(RegistryClient('{registry_addr}', '{rpc}', {chain}).get('{args.run_id}'))\"")


if __name__ == "__main__":
    main()
