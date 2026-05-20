# `AgentAttestationRegistry`

Minimal Solidity registry for signed AI-agent-run attestations.

## Deploy (Mantle Sepolia testnet, free)

Using [foundry](https://book.getfoundry.sh/):

```bash
forge create \
  --rpc-url https://rpc.sepolia.mantle.xyz \
  --private-key $YOUR_KEY \
  contracts/AgentAttestationRegistry.sol:AgentAttestationRegistry
```

Or with `hardhat`, or any other EVM tool you prefer. The contract
itself has no constructor args, no admin, no upgrade path. It's
~50 lines.

## Compatibility

- EVM ≥ Shanghai (Solidity 0.8.20 baseline)
- ABI for off-chain integration is hardcoded in
  `src/mantle_agent_attest/onchain.py` so you don't need a build
  artifact to call it from Python.

## Security notes

- `submit` is permissionless. Anyone can post `(runId, root, sig)` —
  but the on-chain `signer` field is recovered from the signature,
  so impersonation isn't possible; only the holder of the agent's
  key can produce a valid signature.
- Once an `runId` is submitted, it's locked. Pick run IDs that
  embed a timestamp or UUID so they don't collide between teams.
- `ts` is `block.timestamp`; treat it as approximate.
