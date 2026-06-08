# mantle-agent-attest

[![PyPI](https://img.shields.io/pypi/v/mantle-agent-attest.svg)](https://pypi.org/project/mantle-agent-attest/)

![demo](docs/demo.gif)

Verifiable AI-agent-run attestations on the [Mantle](https://www.mantle.xyz/)
EVM L2. Built for the
[Mantle Turing Test Phase 2](https://dorahacks.io/) hackathon on DoraHacks.

## The pitch

AI agents are increasingly running unattended (scraping, payments,
trades). The Turing-test question becomes: **how do you prove a given
log came from a specific agent and wasn't doctored?**

`mantle-agent-attest` does this in three steps:

1. **Hash** the agent's JSONL audit log (e.g. from
   [birddog](https://github.com/MukundaKatta/birddog) or
   [agentleash](https://github.com/MukundaKatta/agentleash)) into a
   Merkle root.
2. **Sign** the root with the agent's EVM key (personal-sign).
3. **Post** the `(runId, root, signature)` triple on-chain to a tiny
   `AgentAttestationRegistry` contract on Mantle.

Anyone can later verify:
- *"this single event was part of run X"* (Merkle inclusion proof)
- *"run X was signed by agent Y"* (ecrecover on-chain)

## Install

```bash
pip install mantle-agent-attest                # core (Merkle + sign)
pip install "mantle-agent-attest[onchain]"     # + web3 for on-chain submit/read
```

Python 3.10+.

## Quickstart (offline)

```python
import json
from mantle_agent_attest import build_attestation, verify_inclusion

# any JSONL agent log works (birddog, agentleash, your own)
events = [json.loads(line) for line in open("runs/watchdog.jsonl")]

att = build_attestation(
    events,
    run_id="scrape-2026-05-20",
    signer_key="0x...",   # your agent's EVM private key
)
print(att.root_hex, att.signature, att.signer)

# prove that one event was part of the run:
target = events[3]
proof  = att.proof_for(3)
assert verify_inclusion(target, proof, att.root)
```

The offline Merkle core (`canonical_event_hash`, `merkle_root`,
`merkle_proof`, `verify_inclusion`) is pure standard library and imports
without `eth_account`. Only the signing helpers (`sign_root`,
`verify_signature`, `build_attestation`) need it, and they raise a clear
`ImportError` if it is missing.

## API reference

All names are importable from the top-level `mantle_agent_attest` package.

### Hashing & Merkle (offline, stdlib-only)

| Function | Signature | Returns |
| --- | --- | --- |
| `canonical_event_hash` | `(event: dict) -> bytes` | 32-byte SHA-256 of the event, JSON-encoded with sorted keys and no whitespace (stable across key reorderings). |
| `merkle_root` | `(leaves: Sequence[bytes]) -> bytes` | 32-byte sorted-pair Merkle root. Empty list yields 32 zero bytes; a single leaf yields itself; odd levels duplicate the last leaf. |
| `merkle_proof` | `(leaves: Sequence[bytes], index: int) -> list[bytes]` | Sibling hashes needed to recompute the root from `leaves[index]`. Raises `ValueError` on empty input and `IndexError` on an out-of-range index. |
| `verify_inclusion` | `(event: dict, proof: Sequence[bytes], root: bytes) -> bool` | `True` if hashing `event` and folding in the proof reproduces `root`. |

### Signing (needs `eth_account`)

| Function | Signature | Returns |
| --- | --- | --- |
| `sign_root` | `(root: bytes, *, signer_key: str) -> str` | 0x-prefixed EIP-191 personal-sign over the 32-byte root. Raises `ValueError` if `root` is not 32 bytes. |
| `verify_signature` | `(root: bytes, signature: str, expected_address: str) -> bool` | `True` if the signature recovers to `expected_address` (case-insensitive). |
| `build_attestation` | `(events, *, run_id: str, signer_key: str) -> Attestation` | Hash every event, Merkle-root them, and sign the root in one call. |

### `Attestation` dataclass

A signed Merkle commitment over one agent run.

- `run_id: str`, `signer: str`, `root: bytes`, `signature: str`, `n_events: int`, `leaves: list[bytes]`
- `root_hex -> str` — the root as a `0x`-prefixed hex string.
- `proof_for(index: int) -> list[bytes]` — inclusion proof for the event at `index`.
- `to_json() -> str` — compact on-the-wire payload (`run_id`, `signer`, `root_hex`, `signature`, `n_events`); omits `leaves`.

### On-chain (needs the `onchain` extra)

`mantle_agent_attest.onchain.RegistryClient(contract_address, rpc_url=..., chain_id=...)`
wraps the deployed registry:

- `submit(att: Attestation, *, sender_key: str, gas: int = 300_000) -> str` — post an attestation, returns the tx hash.
- `get(run_id: str) -> dict` — read back `{signer, root_hex, ts}`.

## Publish on-chain (Mantle Sepolia)

No forge / hardhat needed. The committed
`contracts/AgentAttestationRegistry.json` artifact holds the ABI +
bytecode (compiled with `solc 0.8.24`, optimizer on, 200 runs), and
`examples/deploy_contract.py` deploys straight from it via `web3.py`.

```bash
# 1. Get free Mantle Sepolia gas: https://faucet.sepolia.mantle.xyz/
# 2. Deploy:
pip install "mantle-agent-attest[onchain]"
export DEPLOYER_KEY=0xYourPrivateKey
python examples/deploy_contract.py            # Mantle Sepolia
# python examples/deploy_contract.py --mainnet  # Mantle mainnet

# 3. Use the deployed address:
export MANTLE_REGISTRY=0xDeployedRegistryAddress
export AGENT_KEY=0xYourAgentPrivateKey
python examples/submit_attestation.py runs/watchdog.jsonl --run-id scrape-2026-05-20
```

Mantle Sepolia testnet has free gas via the public faucet.

To recompile the contract from source (only if you change the `.sol`):

```bash
pip install py-solc-x
python scripts/compile.py
```

## Why Mantle

- Cheap, fast EVM L2 — attestations cost cents, not dollars
- Standard `ecrecover` on personal-sign, so any wallet can verify
- The contract is ~50 lines of Solidity; no admin, no upgrade path

## Development & tests

The test suite uses only the Python standard library (`unittest`), so it
runs without installing any test framework:

```bash
python -m unittest discover -s tests
```

The offline Merkle tests run on a bare interpreter. The signing and
end-to-end tests require `eth_account` (a base dependency); install the
package first to exercise them — otherwise they self-skip:

```bash
pip install -e ".[onchain]"
python -m unittest discover -s tests
```

CI (`.github/workflows/ci.yml`) runs both: the full suite with the package
installed across Python 3.10–3.12, plus a no-dependency job proving the
Merkle core imports and passes on its own.

## Companion libraries

`mantle-agent-attest` is the on-chain verification layer for the
[@mukundakatta agent-stack](https://github.com/MukundaKatta):

- [birddog](https://github.com/MukundaKatta/birddog) — audited Bright Data egress (produces the JSONL we hash)
- [agentleash](https://github.com/MukundaKatta/agentleash) — USD/call budget + tool-arg gate (also JSONL)
- [recruitertriage](https://github.com/MukundaKatta/recruitertriage) — small-LM recruiter inbox triage

You can attest any of these audit logs without code changes.

## Security notes

- The deployed registry is permissionless. Anyone can post any `(runId,
  root, sig)`, but `signer` is recovered from the sig, so impersonation
  isn't possible.
- `runId` is locked on first submit; pick collision-resistant IDs.
- `block.timestamp` on `ts` is approximate (~12 sec on Mantle).
- This library is alpha. Don't use the example key on mainnet.

## License

MIT
