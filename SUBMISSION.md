# Mantle Turing Test Phase 2 — submission copy (mantle-agent-attest)

Event: DoraHacks "Mantle Turing Test Phase 2" — Blockchain + AI + trading,
6 tracks, $100K. Deadline 2026-06-15 15:59 UTC.

Repo: https://github.com/MukundaKatta/mantle-agent-attest
PyPI: https://pypi.org/project/mantle-agent-attest/

## Project title

    mantle-agent-attest

## Tagline (one line)

    Verifiable on-chain attestations that prove a given AI-agent run log came
    from a specific agent and was not doctored — on the Mantle EVM L2.

## Short description

    AI agents increasingly run unattended (scraping, payments, trades). The
    Turing-test question becomes: how do you prove a log came from a specific
    agent and was not tampered with? mantle-agent-attest hashes an agent's
    JSONL audit log into a Merkle root, signs the root with the agent's EVM
    key, and posts the (runId, root, signature) triple to a tiny registry
    contract on Mantle. Anyone can later prove a single event was part of a run
    (Merkle inclusion) and that the run was signed by a specific agent
    (on-chain ecrecover).

## Long description

    Three steps:

      1. Hash  — Merkle-root the agent's JSONL audit log (works with logs from
                 birddog, agentleash, or any JSONL).
      2. Sign  — personal-sign (EIP-191) the root with the agent's EVM key.
      3. Post  — write (runId, root, signature) on-chain to a ~50-line
                 AgentAttestationRegistry contract on Mantle.

    Verification is permissionless:
      - "this single event was part of run X" via a Merkle inclusion proof
      - "run X was signed by agent Y" via ecrecover on-chain (no admin needed)

    The registry is permissionless and has no admin or upgrade path: anyone can
    post any triple, but the signer is recovered from the signature, so
    impersonation is impossible. runId is locked on first submit. No forge or
    hardhat needed — the committed contract artifact ships ABI + bytecode
    (solc 0.8.24, optimizer 200 runs) and deploys straight from web3.py.

## Why Mantle

    - Cheap, fast EVM L2 — attestations cost cents, not dollars.
    - Standard ecrecover on personal-sign, so any wallet can verify.
    - Contract is ~50 lines of Solidity; no admin, no upgrade path.
    - Free Mantle Sepolia gas via the public faucet for testing.

## Tech tags

    blockchain, mantle, evm, layer-2, smart-contract, solidity, web3,
    merkle-proof, ecrecover, eip-191, ai-agent, attestation, audit-log,
    python, mit

## Links

  - Repo: https://github.com/MukundaKatta/mantle-agent-attest
  - PyPI: https://pypi.org/project/mantle-agent-attest/
  - Offline quickstart: see README (build_attestation + verify_inclusion, no chain needed)

## Submission requirement checklist

  - [x] Public repo with working code (Merkle + sign verified offline)
  - [x] Mantle integration: registry contract + web3.py deploy/submit scripts
  - [ ] Deploy registry on-chain — USER TODO. Needs your EVM key + gas:
          1. Faucet: https://faucet.sepolia.mantle.xyz/
          2. export DEPLOYER_KEY=0x... ; python examples/deploy_contract.py
             (add --mainnet for Mantle mainnet)
          3. Record the deployed registry address for the submission.
  - [ ] Live attestation tx hash — USER TODO. After deploy:
          export MANTLE_REGISTRY=0x... ; export AGENT_KEY=0x...
          python examples/submit_attestation.py runs/<log>.jsonl --run-id <id>
          Capture the tx hash / explorer link as proof.
  - [ ] Demo video — USER TODO if the track requires it.

## Notes

  - Alpha library; do not use the example key on mainnet.
  - Confirm which of the 6 tracks to file under before submitting (this is the
    attestation/verifiability angle, not a trading bot).
