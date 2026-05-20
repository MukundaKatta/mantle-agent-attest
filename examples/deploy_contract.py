"""Deploy AgentAttestationRegistry to Mantle (Sepolia or mainnet).

Uses the precompiled artifact at `contracts/AgentAttestationRegistry.json`
so you don't need solc / forge / hardhat locally.

Requires the [onchain] extra:

    pip install "mantle-agent-attest[onchain]"

Run:

    # 1. Get free Mantle Sepolia gas: https://faucet.sepolia.mantle.xyz/
    # 2. Export your deployer key (DON'T commit it):
    export DEPLOYER_KEY=0xYourPrivateKey

    # 3. Deploy:
    python examples/deploy_contract.py             # Mantle Sepolia (default)
    python examples/deploy_contract.py --mainnet   # Mantle mainnet
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path


MANTLE_SEPOLIA_RPC = "https://rpc.sepolia.mantle.xyz"
MANTLE_SEPOLIA_CHAIN_ID = 5003
MANTLE_MAINNET_RPC = "https://rpc.mantle.xyz"
MANTLE_MAINNET_CHAIN_ID = 5000


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mainnet", action="store_true",
                    help="Deploy to Mantle mainnet instead of Sepolia.")
    args = ap.parse_args()

    key = os.environ.get("DEPLOYER_KEY")
    if not key:
        print("ERROR: set DEPLOYER_KEY env var (0x-prefixed private key).",
              file=sys.stderr)
        sys.exit(1)

    artifact_path = Path(__file__).parent.parent / "contracts" / "AgentAttestationRegistry.json"
    if not artifact_path.exists():
        print(f"ERROR: missing artifact at {artifact_path}", file=sys.stderr)
        print("Recompile with: python scripts/compile.py", file=sys.stderr)
        sys.exit(2)

    artifact = json.loads(artifact_path.read_text())
    bytecode = artifact["bytecode"]
    abi = artifact["abi"]

    try:
        from eth_account import Account
        from web3 import Web3
    except Exception as e:
        print('ERROR: install with: pip install "mantle-agent-attest[onchain]"',
              file=sys.stderr)
        raise

    if args.mainnet:
        rpc, chain, label = MANTLE_MAINNET_RPC, MANTLE_MAINNET_CHAIN_ID, "mainnet"
    else:
        rpc, chain, label = MANTLE_SEPOLIA_RPC, MANTLE_SEPOLIA_CHAIN_ID, "Sepolia"

    w3 = Web3(Web3.HTTPProvider(rpc))
    if not w3.is_connected():
        print(f"ERROR: cannot reach RPC at {rpc}", file=sys.stderr)
        sys.exit(3)

    deployer = Account.from_key(key)
    balance_wei = w3.eth.get_balance(deployer.address)
    balance_mnt = w3.from_wei(balance_wei, "ether")
    print(f"network:   Mantle {label} (chain {chain})")
    print(f"deployer:  {deployer.address}")
    print(f"balance:   {balance_mnt} MNT")
    if balance_wei == 0:
        if args.mainnet:
            print("\nERROR: deployer has no MNT on Mantle mainnet.",
                  file=sys.stderr)
        else:
            print("\nERROR: deployer has no MNT on Mantle Sepolia.",
                  file=sys.stderr)
            print("Get free testnet MNT: https://faucet.sepolia.mantle.xyz/",
                  file=sys.stderr)
        sys.exit(4)

    c = w3.eth.contract(abi=abi, bytecode=bytecode)
    tx = c.constructor().build_transaction({
        "from": deployer.address,
        "nonce": w3.eth.get_transaction_count(deployer.address),
        "chainId": chain,
        "gas": 800_000,
        "maxFeePerGas": w3.eth.gas_price,
        "maxPriorityFeePerGas": w3.to_wei(1, "gwei"),
    })
    signed = Account.sign_transaction(tx, private_key=key)
    raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
    tx_hash = w3.eth.send_raw_transaction(raw)
    print(f"\ntx sent:   {tx_hash.hex()}")
    print("waiting for confirmation...")

    receipt = None
    for _ in range(60):
        try:
            receipt = w3.eth.get_transaction_receipt(tx_hash)
            if receipt is not None:
                break
        except Exception:
            pass
        time.sleep(2)

    if receipt is None:
        print("ERROR: timed out waiting for receipt", file=sys.stderr)
        sys.exit(5)

    addr = receipt.contractAddress
    print(f"\ndeployed!  {addr}")
    print(f"block:     {receipt.blockNumber}")
    print(f"gas used:  {receipt.gasUsed}")
    explorer = (
        "https://explorer.mantle.xyz" if args.mainnet
        else "https://explorer.sepolia.mantle.xyz"
    )
    print(f"explorer:  {explorer}/address/{addr}")
    print()
    print("now run:")
    print(f"  export MANTLE_REGISTRY={addr}")
    print("  python examples/submit_attestation.py path/to/run.jsonl --run-id ...")


if __name__ == "__main__":
    main()
