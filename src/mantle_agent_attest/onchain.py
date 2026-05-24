"""Optional on-chain bits. Requires `pip install \"mantle-agent-attest[onchain]\"`.

Targets the deployed `AgentAttestationRegistry` Solidity contract in
`contracts/AgentAttestationRegistry.sol`. Works against any EVM chain
but the defaults point at Mantle networks:

  - Mantle mainnet:   chain_id 5000,   rpc https://rpc.mantle.xyz
  - Mantle Sepolia:   chain_id 5003,   rpc https://rpc.sepolia.mantle.xyz
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .attest import Attestation


MANTLE_MAINNET_RPC = "https://rpc.mantle.xyz"
MANTLE_MAINNET_CHAIN_ID = 5000

MANTLE_SEPOLIA_RPC = "https://rpc.sepolia.mantle.xyz"
MANTLE_SEPOLIA_CHAIN_ID = 5003

# ABI for the on-chain registry. Two methods we care about:
#   submit(bytes32 runId, bytes32 root, bytes signature)
#   get(bytes32 runId) -> (address signer, bytes32 root, uint64 ts)
# plus an Attested(runId, signer, root) event.
REGISTRY_ABI: list[dict] = [
    {
        "type": "function",
        "name": "submit",
        "stateMutability": "nonpayable",
        "inputs": [
            {"name": "runId", "type": "bytes32"},
            {"name": "root", "type": "bytes32"},
            {"name": "signature", "type": "bytes"},
        ],
        "outputs": [],
    },
    {
        "type": "function",
        "name": "get",
        "stateMutability": "view",
        "inputs": [{"name": "runId", "type": "bytes32"}],
        "outputs": [
            {"name": "signer", "type": "address"},
            {"name": "root", "type": "bytes32"},
            {"name": "ts", "type": "uint64"},
        ],
    },
    {
        "type": "event",
        "name": "Attested",
        "anonymous": False,
        "inputs": [
            {"indexed": True, "name": "runId", "type": "bytes32"},
            {"indexed": True, "name": "signer", "type": "address"},
            {"indexed": False, "name": "root", "type": "bytes32"},
        ],
    },
]


@dataclass
class RegistryClient:
    """Thin web3 wrapper. Lazy-imports web3 so the core lib stays
    dependency-light."""

    contract_address: str
    rpc_url: str = MANTLE_SEPOLIA_RPC
    chain_id: int = MANTLE_SEPOLIA_CHAIN_ID

    def _w3(self):
        try:
            from web3 import Web3
        except Exception as e:  # pragma: no cover - import guard
            raise RuntimeError(
                'mantle-agent-attest[onchain] is required. '
                'Install with: pip install "mantle-agent-attest[onchain]"'
            ) from e
        return Web3(Web3.HTTPProvider(self.rpc_url))

    def _contract(self):
        w3 = self._w3()
        return w3, w3.eth.contract(address=self.contract_address, abi=REGISTRY_ABI)

    def submit(
        self,
        att: Attestation,
        *,
        sender_key: str,
        gas: int = 300_000,
    ) -> str:
        """Post an attestation. Returns the tx hash hex string."""
        from eth_account import Account

        w3, c = self._contract()
        sender = Account.from_key(sender_key).address
        run_id_bytes = _run_id_bytes32(att.run_id)
        sig_bytes = bytes.fromhex(att.signature.removeprefix("0x"))

        tx = c.functions.submit(run_id_bytes, att.root, sig_bytes).build_transaction({
            "from": sender,
            "nonce": w3.eth.get_transaction_count(sender),
            "chainId": self.chain_id,
            "gas": gas,
            "maxFeePerGas": w3.eth.gas_price,
            "maxPriorityFeePerGas": w3.to_wei(1, "gwei"),
        })
        signed = Account.sign_transaction(tx, private_key=sender_key)
        # eth_account 0.13+ renamed `rawTransaction` to `raw_transaction`;
        # accept either so we work on both web3 v6 and v7 era installs.
        raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
        tx_hash = w3.eth.send_raw_transaction(raw)
        return tx_hash.hex()

    def get(self, run_id: str) -> dict[str, Any]:
        """Read back an attestation. Returns {signer, root_hex, ts}."""
        _, c = self._contract()
        run_id_bytes = _run_id_bytes32(run_id)
        signer, root, ts = c.functions.get(run_id_bytes).call()
        return {
            "signer": signer,
            "root_hex": "0x" + bytes(root).hex(),
            "ts": int(ts),
        }


def _run_id_bytes32(run_id: str) -> bytes:
    """Coerce a free-form run id into a bytes32. We sha256 it so callers
    can use any string; the contract just stores it as a bytes32 key."""
    import hashlib

    return hashlib.sha256(run_id.encode("utf-8")).digest()
