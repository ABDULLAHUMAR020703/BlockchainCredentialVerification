// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title  CredentialRegistry
 * @author AI-Enhanced Credential Verification System
 * @notice On-chain registry for academic credential verification.
 *         Stores credential hashes and tracks their status (valid / revoked).
 *         Only the contract owner (admin) may issue or revoke credentials.
 *
 * ─────────────────────────────────────────────────────────────────────────────
 *  Storage layout
 * ─────────────────────────────────────────────────────────────────────────────
 *  credentials : mapping(bytes32 => CredentialStatus)
 *                Maps a credential hash to its current status.
 *
 *  CredentialStatus enum:
 *    NotIssued (0) — hash has never been recorded
 *    Valid     (1) — credential is active and verifiable
 *    Revoked   (2) — credential has been revoked by the admin
 * ─────────────────────────────────────────────────────────────────────────────
 */
contract CredentialRegistry {

    // ─── Types ─────────────────────────────────────────────────────────────
    enum CredentialStatus {
        NotIssued,   // 0 — default, never recorded
        Valid,       // 1 — credential is active
        Revoked      // 2 — credential was revoked
    }

    // ─── State Variables ───────────────────────────────────────────────────
    /// @notice Address of the contract owner (admin).
    address public owner;

    /// @notice Maps a credential hash to its current status.
    mapping(bytes32 => CredentialStatus) public credentials;

    /// @notice Total number of credentials ever issued (including revoked).
    uint256 public totalCredentials;

    // ─── Events ────────────────────────────────────────────────────────────
    /// @notice Emitted when a new credential is issued.
    /// @param hash      The keccak-256 hash of the credential document.
    /// @param issuer    Address of the admin who issued the credential.
    /// @param timestamp Block timestamp at issuance.
    event CredentialIssued(
        bytes32 indexed hash,
        address indexed issuer,
        uint256 timestamp
    );

    /// @notice Emitted when a credential is revoked.
    /// @param hash      The credential hash that was revoked.
    /// @param revoker   Address of the admin who revoked the credential.
    /// @param timestamp Block timestamp at revocation.
    event CredentialRevoked(
        bytes32 indexed hash,
        address indexed revoker,
        uint256 timestamp
    );

    /// @notice Emitted when contract ownership is transferred.
    event OwnershipTransferred(
        address indexed previousOwner,
        address indexed newOwner
    );

    // ─── Errors ────────────────────────────────────────────────────────────
    /// @dev Thrown when a non-owner calls a restricted function.
    error OwnableUnauthorized(address caller);

    /// @dev Thrown when trying to issue a credential that already exists.
    error CredentialAlreadyExists(bytes32 hash);

    /// @dev Thrown when trying to verify/revoke a hash that was never issued.
    error CredentialDoesNotExist(bytes32 hash);

    /// @dev Thrown when trying to revoke a credential that is already revoked.
    error CredentialAlreadyRevoked(bytes32 hash);

    /// @dev Thrown when transferring ownership to the zero address.
    error InvalidOwnerAddress();

    // ─── Modifiers ─────────────────────────────────────────────────────────
    /// @notice Restricts function access to the contract owner.
    modifier onlyOwner() {
        if (msg.sender != owner) {
            revert OwnableUnauthorized(msg.sender);
        }
        _;
    }

    // ─── Constructor ───────────────────────────────────────────────────────
    /// @notice Deploys the contract and sets the deployer as owner (admin).
    constructor() {
        owner = msg.sender;
        emit OwnershipTransferred(address(0), msg.sender);
    }

    // ═══════════════════════════════════════════════════════════════════════
    //  Core Functions
    // ═══════════════════════════════════════════════════════════════════════

    /**
     * @notice Issue a new credential by storing its hash on-chain.
     * @dev    Only the contract owner (admin) may call this function.
     *         Reverts if the hash has already been issued.
     * @param  _hash  The keccak-256 hash of the credential document.
     *
     * Example usage (ethers.js):
     *   const hash = ethers.keccak256(ethers.toUtf8Bytes("BSc Computer Science - Alice - 2025"));
     *   await registry.issueCredential(hash);
     */
    function issueCredential(bytes32 _hash) external onlyOwner {
        if (credentials[_hash] != CredentialStatus.NotIssued) {
            revert CredentialAlreadyExists(_hash);
        }

        credentials[_hash] = CredentialStatus.Valid;
        totalCredentials++;

        emit CredentialIssued(_hash, msg.sender, block.timestamp);
    }

    /**
     * @notice Verify whether a credential hash is valid (issued and not revoked).
     * @dev    This is a view function — no gas cost when called off-chain.
     * @param  _hash  The credential hash to verify.
     * @return isValid  True if the credential is currently valid, false otherwise.
     *
     * Example usage (ethers.js):
     *   const isValid = await registry.verifyCredential(hash);
     *   console.log("Credential valid:", isValid);
     */
    function verifyCredential(bytes32 _hash) external view returns (bool isValid) {
        return credentials[_hash] == CredentialStatus.Valid;
    }

    /**
     * @notice Revoke an existing credential.
     * @dev    Only the contract owner (admin) may call this function.
     *         Reverts if the credential was never issued or is already revoked.
     * @param  _hash  The credential hash to revoke.
     *
     * Example usage (ethers.js):
     *   await registry.revokeCredential(hash);
     */
    function revokeCredential(bytes32 _hash) external onlyOwner {
        CredentialStatus status = credentials[_hash];

        if (status == CredentialStatus.NotIssued) {
            revert CredentialDoesNotExist(_hash);
        }
        if (status == CredentialStatus.Revoked) {
            revert CredentialAlreadyRevoked(_hash);
        }

        credentials[_hash] = CredentialStatus.Revoked;

        emit CredentialRevoked(_hash, msg.sender, block.timestamp);
    }

    // ═══════════════════════════════════════════════════════════════════════
    //  View Helpers
    // ═══════════════════════════════════════════════════════════════════════

    /**
     * @notice Get the raw status enum for a credential hash.
     * @param  _hash  The credential hash to query.
     * @return status 0 = NotIssued, 1 = Valid, 2 = Revoked
     */
    function getCredentialStatus(bytes32 _hash) external view returns (CredentialStatus) {
        return credentials[_hash];
    }

    // ═══════════════════════════════════════════════════════════════════════
    //  Ownership Management
    // ═══════════════════════════════════════════════════════════════════════

    /**
     * @notice Transfer contract ownership to a new admin.
     * @dev    Only the current owner may call this function.
     * @param  _newOwner  Address of the new owner.
     */
    function transferOwnership(address _newOwner) external onlyOwner {
        if (_newOwner == address(0)) {
            revert InvalidOwnerAddress();
        }
        emit OwnershipTransferred(owner, _newOwner);
        owner = _newOwner;
    }
}
