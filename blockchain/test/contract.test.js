/**
 * ─────────────────────────────────────────────────────────────────────────────
 *  Test Suite — CredentialRegistry Smart Contract
 * ─────────────────────────────────────────────────────────────────────────────
 *
 *  Run:  npx hardhat test
 *        npx hardhat test --grep "Issuance"
 *
 *  Coverage breakdown:
 *    ✓ Ownership & access control
 *    ✓ Credential issuance (happy path + edge cases)
 *    ✓ Credential verification (valid, revoked, non-existent)
 *    ✓ Credential revocation (happy path + edge cases)
 *    ✓ Ownership transfer
 *    ✓ Event emission validation
 * ─────────────────────────────────────────────────────────────────────────────
 */

const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("CredentialRegistry", function () {
  let registry;
  let owner, user1, user2;

  // Sample credential hashes (bytes32) — simulating keccak256 of real documents
  const HASH_1 = ethers.keccak256(ethers.toUtf8Bytes("BSc Computer Science - Alice - 2025"));
  const HASH_2 = ethers.keccak256(ethers.toUtf8Bytes("MSc Data Science - Bob - 2025"));
  const HASH_3 = ethers.keccak256(ethers.toUtf8Bytes("PhD AI - Charlie - 2025"));
  const NON_EXISTENT_HASH = ethers.keccak256(ethers.toUtf8Bytes("does-not-exist"));

  // Enum values for readability
  const STATUS = { NotIssued: 0, Valid: 1, Revoked: 2 };

  beforeEach(async function () {
    [owner, user1, user2] = await ethers.getSigners();

    const CredentialRegistry = await ethers.getContractFactory("CredentialRegistry");
    registry = await CredentialRegistry.deploy();
    await registry.waitForDeployment();
  });

  // ═══════════════════════════════════════════════════════════════════════
  //  1. Ownership & Access Control
  // ═══════════════════════════════════════════════════════════════════════

  describe("Ownership", function () {
    it("should set deployer as owner", async function () {
      expect(await registry.owner()).to.equal(owner.address);
    });

    it("should emit OwnershipTransferred on deployment", async function () {
      const CredentialRegistry = await ethers.getContractFactory("CredentialRegistry");
      const freshRegistry = await CredentialRegistry.deploy();

      // Check the deployment transaction emitted the event
      await expect(freshRegistry.deploymentTransaction())
        .to.emit(freshRegistry, "OwnershipTransferred")
        .withArgs(ethers.ZeroAddress, owner.address);
    });

    it("should allow owner to transfer ownership", async function () {
      await expect(registry.transferOwnership(user1.address))
        .to.emit(registry, "OwnershipTransferred")
        .withArgs(owner.address, user1.address);

      expect(await registry.owner()).to.equal(user1.address);
    });

    it("should reject ownership transfer to zero address", async function () {
      await expect(
        registry.transferOwnership(ethers.ZeroAddress)
      ).to.be.revertedWithCustomError(registry, "InvalidOwnerAddress");
    });

    it("should reject ownership transfer by non-owner", async function () {
      await expect(
        registry.connect(user1).transferOwnership(user2.address)
      ).to.be.revertedWithCustomError(registry, "OwnableUnauthorized")
        .withArgs(user1.address);
    });
  });

  // ═══════════════════════════════════════════════════════════════════════
  //  2. Credential Issuance
  // ═══════════════════════════════════════════════════════════════════════

  describe("Issuance", function () {
    it("should issue a credential successfully", async function () {
      await registry.issueCredential(HASH_1);
      expect(await registry.verifyCredential(HASH_1)).to.be.true;
    });

    it("should set credential status to Valid after issuance", async function () {
      await registry.issueCredential(HASH_1);
      expect(await registry.getCredentialStatus(HASH_1)).to.equal(STATUS.Valid);
    });

    it("should increment totalCredentials counter", async function () {
      expect(await registry.totalCredentials()).to.equal(0);

      await registry.issueCredential(HASH_1);
      expect(await registry.totalCredentials()).to.equal(1);

      await registry.issueCredential(HASH_2);
      expect(await registry.totalCredentials()).to.equal(2);
    });

    it("should emit CredentialIssued event with correct args", async function () {
      const tx = registry.issueCredential(HASH_1);

      await expect(tx)
        .to.emit(registry, "CredentialIssued")
        .withArgs(HASH_1, owner.address, (ts) => ts > 0);
    });

    it("should issue multiple distinct credentials", async function () {
      await registry.issueCredential(HASH_1);
      await registry.issueCredential(HASH_2);
      await registry.issueCredential(HASH_3);

      expect(await registry.totalCredentials()).to.equal(3);
      expect(await registry.verifyCredential(HASH_1)).to.be.true;
      expect(await registry.verifyCredential(HASH_2)).to.be.true;
      expect(await registry.verifyCredential(HASH_3)).to.be.true;
    });

    it("should reject duplicate credential issuance", async function () {
      await registry.issueCredential(HASH_1);
      await expect(
        registry.issueCredential(HASH_1)
      ).to.be.revertedWithCustomError(registry, "CredentialAlreadyExists")
        .withArgs(HASH_1);
    });

    it("should reject re-issuance of a revoked credential", async function () {
      await registry.issueCredential(HASH_1);
      await registry.revokeCredential(HASH_1);

      await expect(
        registry.issueCredential(HASH_1)
      ).to.be.revertedWithCustomError(registry, "CredentialAlreadyExists")
        .withArgs(HASH_1);
    });

    it("should reject issuance by non-owner", async function () {
      await expect(
        registry.connect(user1).issueCredential(HASH_1)
      ).to.be.revertedWithCustomError(registry, "OwnableUnauthorized")
        .withArgs(user1.address);
    });
  });

  // ═══════════════════════════════════════════════════════════════════════
  //  3. Credential Verification
  // ═══════════════════════════════════════════════════════════════════════

  describe("Verification", function () {
    it("should return true for a valid credential", async function () {
      await registry.issueCredential(HASH_1);
      expect(await registry.verifyCredential(HASH_1)).to.be.true;
    });

    it("should return false for a non-existent credential", async function () {
      expect(await registry.verifyCredential(NON_EXISTENT_HASH)).to.be.false;
    });

    it("should return false for a revoked credential", async function () {
      await registry.issueCredential(HASH_1);
      await registry.revokeCredential(HASH_1);
      expect(await registry.verifyCredential(HASH_1)).to.be.false;
    });

    it("should return correct status via getCredentialStatus", async function () {
      // Before issuance
      expect(await registry.getCredentialStatus(HASH_1)).to.equal(STATUS.NotIssued);

      // After issuance
      await registry.issueCredential(HASH_1);
      expect(await registry.getCredentialStatus(HASH_1)).to.equal(STATUS.Valid);

      // After revocation
      await registry.revokeCredential(HASH_1);
      expect(await registry.getCredentialStatus(HASH_1)).to.equal(STATUS.Revoked);
    });

    it("should allow anyone to verify (no access restriction)", async function () {
      await registry.issueCredential(HASH_1);

      // user1 (non-owner) can verify
      expect(await registry.connect(user1).verifyCredential(HASH_1)).to.be.true;
    });
  });

  // ═══════════════════════════════════════════════════════════════════════
  //  4. Credential Revocation
  // ═══════════════════════════════════════════════════════════════════════

  describe("Revocation", function () {
    beforeEach(async function () {
      await registry.issueCredential(HASH_1);
    });

    it("should revoke a credential successfully", async function () {
      await registry.revokeCredential(HASH_1);
      expect(await registry.verifyCredential(HASH_1)).to.be.false;
      expect(await registry.getCredentialStatus(HASH_1)).to.equal(STATUS.Revoked);
    });

    it("should emit CredentialRevoked event with correct args", async function () {
      await expect(registry.revokeCredential(HASH_1))
        .to.emit(registry, "CredentialRevoked")
        .withArgs(HASH_1, owner.address, (ts) => ts > 0);
    });

    it("should not change totalCredentials after revocation", async function () {
      expect(await registry.totalCredentials()).to.equal(1);
      await registry.revokeCredential(HASH_1);
      expect(await registry.totalCredentials()).to.equal(1);
    });

    it("should reject revoking a non-existent credential", async function () {
      await expect(
        registry.revokeCredential(NON_EXISTENT_HASH)
      ).to.be.revertedWithCustomError(registry, "CredentialDoesNotExist")
        .withArgs(NON_EXISTENT_HASH);
    });

    it("should reject revoking an already-revoked credential", async function () {
      await registry.revokeCredential(HASH_1);
      await expect(
        registry.revokeCredential(HASH_1)
      ).to.be.revertedWithCustomError(registry, "CredentialAlreadyRevoked")
        .withArgs(HASH_1);
    });

    it("should reject revocation by non-owner", async function () {
      await expect(
        registry.connect(user1).revokeCredential(HASH_1)
      ).to.be.revertedWithCustomError(registry, "OwnableUnauthorized")
        .withArgs(user1.address);
    });
  });

  // ═══════════════════════════════════════════════════════════════════════
  //  5. Ownership Transfer + Access After Transfer
  // ═══════════════════════════════════════════════════════════════════════

  describe("Access after ownership transfer", function () {
    it("should allow new owner to issue after transfer", async function () {
      await registry.transferOwnership(user1.address);
      await registry.connect(user1).issueCredential(HASH_1);
      expect(await registry.verifyCredential(HASH_1)).to.be.true;
    });

    it("should deny old owner after transfer", async function () {
      await registry.transferOwnership(user1.address);
      await expect(
        registry.issueCredential(HASH_1)
      ).to.be.revertedWithCustomError(registry, "OwnableUnauthorized")
        .withArgs(owner.address);
    });
  });
});
