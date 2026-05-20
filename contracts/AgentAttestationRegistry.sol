// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title AgentAttestationRegistry
/// @notice Tiny on-chain registry for signed AI-agent-run attestations.
///         Submitting writes (signer, root, timestamp) under a runId.
///         The signer is recovered from a personal-sign over the root,
///         so off-chain code can attest to a run without needing a relay.
/// @dev    Designed for Mantle L2 (chain_id 5000 / 5003) but the contract
///         is plain EVM and works anywhere.
contract AgentAttestationRegistry {
    struct Attestation {
        address signer;
        bytes32 root;
        uint64 ts;
    }

    /// @dev runId -> Attestation. runIds are typically sha256("scrape-2026-05-20-xyz")
    ///      or any other 32-byte identifier the caller picks.
    mapping(bytes32 => Attestation) public attestations;

    event Attested(bytes32 indexed runId, address indexed signer, bytes32 root);

    /// @notice Submit a signed attestation for a run.
    /// @param runId      Free-form 32-byte identifier (use sha256 of a string).
    /// @param root       Merkle root over the run's audit events.
    /// @param signature  EIP-191 personal-sign over `root` by the agent's key.
    function submit(bytes32 runId, bytes32 root, bytes calldata signature) external {
        require(attestations[runId].ts == 0, "runId taken");
        address signer = _recover(root, signature);
        require(signer != address(0), "bad sig");

        attestations[runId] = Attestation({
            signer: signer,
            root: root,
            ts: uint64(block.timestamp)
        });
        emit Attested(runId, signer, root);
    }

    /// @notice Read an attestation. Returns zeros if missing.
    function get(bytes32 runId) external view returns (address, bytes32, uint64) {
        Attestation memory a = attestations[runId];
        return (a.signer, a.root, a.ts);
    }

    // -------- EIP-191 personal-sign recovery (no OZ dep) -------------------

    function _recover(bytes32 root, bytes calldata sig) internal pure returns (address) {
        if (sig.length != 65) return address(0);
        bytes32 r;
        bytes32 s;
        uint8 v;
        // assembly to peel (r, s, v) out of the 65-byte signature
        assembly {
            r := calldataload(sig.offset)
            s := calldataload(add(sig.offset, 32))
            v := byte(0, calldataload(add(sig.offset, 64)))
        }
        if (v < 27) v += 27;
        // wrap root with the standard prefix to match `personal_sign`
        bytes32 digest = keccak256(
            abi.encodePacked("\x19Ethereum Signed Message:\n32", root)
        );
        return ecrecover(digest, v, r, s);
    }
}
