/**
 * ─────────────────────────────────────────────────────────────────────────────
 *  Deployment Script — CredentialRegistry
 * ─────────────────────────────────────────────────────────────────────────────
 *
 *  Usage:
 *    npx hardhat run scripts/deploy.js --network localhost
 *    npx hardhat run scripts/deploy.js --network sepolia
 *
 *  Prerequisites:
 *    1. Start a local Hardhat node:  npx hardhat node
 *    2. Compile contracts:           npx hardhat compile
 * ─────────────────────────────────────────────────────────────────────────────
 */

const hre = require("hardhat");

async function main() {
  console.log("═══════════════════════════════════════════════════════════");
  console.log("  CredentialRegistry — Deployment");
  console.log("═══════════════════════════════════════════════════════════\n");

  // ── 1. Get deployer info ──────────────────────────────────────────────
  const [deployer] = await hre.ethers.getSigners();
  const balance = await hre.ethers.provider.getBalance(deployer.address);

  console.log("  Network :", hre.network.name);
  console.log("  Deployer:", deployer.address);
  console.log("  Balance :", hre.ethers.formatEther(balance), "ETH\n");

  // ── 2. Deploy CredentialRegistry ──────────────────────────────────────
  console.log("  Deploying CredentialRegistry ...");
  const CredentialRegistry = await hre.ethers.getContractFactory("CredentialRegistry");
  const registry = await CredentialRegistry.deploy();
  await registry.waitForDeployment();

  const contractAddress = await registry.getAddress();
  console.log("  ✅ Deployed to:", contractAddress);

  // ── 3. Verify owner ──────────────────────────────────────────────────
  const owner = await registry.owner();
  console.log("  Owner   :", owner);

  // ── 4. Quick smoke test ──────────────────────────────────────────────
  console.log("\n  Running smoke test ...");
  const testHash = hre.ethers.keccak256(hre.ethers.toUtf8Bytes("deploy-test"));

  const tx = await registry.issueCredential(testHash);
  await tx.wait();
  console.log("  ✅ Issued test credential");

  const isValid = await registry.verifyCredential(testHash);
  console.log("  ✅ Verification result:", isValid);

  const revokeTx = await registry.revokeCredential(testHash);
  await revokeTx.wait();
  console.log("  ✅ Revoked test credential");

  const isValidAfterRevoke = await registry.verifyCredential(testHash);
  console.log("  ✅ Post-revoke verification:", isValidAfterRevoke);

  // ── 5. Print summary ─────────────────────────────────────────────────
  console.log("\n═══════════════════════════════════════════════════════════");
  console.log("  Deployment complete!");
  console.log("═══════════════════════════════════════════════════════════");
  console.log(`\n  ⚠  Update your .env file:`);
  console.log(`     CONTRACT_ADDRESS=${contractAddress}\n`);
}

main()
  .then(() => process.exit(0))
  .catch((error) => {
    console.error("\n  ❌ Deployment failed:\n", error);
    process.exit(1);
  });
