"""
Blockchain interaction service — Web3.py bindings for CredentialRegistry.

Contract ABI (bytes32 credential commitment):
  - issueCredential(bytes32 hash)
  - verifyCredential(bytes32 hash) returns (bool)
  - revokeCredential(bytes32 hash)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Union

from web3 import Web3

from app.config import settings


class BlockchainConfigurationError(RuntimeError):
    """Raised when RPC, contract address, ABI, or signer key is missing or invalid."""


HexOrBytes32 = Union[str, bytes]


class BlockchainService:
    """Manages signing and calls to the CredentialRegistry smart contract."""

    def __init__(self) -> None:
        if not (settings.DEPLOYER_PRIVATE_KEY or "").strip():
            raise BlockchainConfigurationError(
                "DEPLOYER_PRIVATE_KEY is not set; cannot sign transactions."
            )

        self.w3 = Web3(Web3.HTTPProvider(settings.RPC_URL))
        try:
            self.w3.eth.block_number
        except Exception as e:
            raise BlockchainConfigurationError(
                f"No usable Ethereum JSON-RPC at RPC_URL={settings.RPC_URL!r}: {e}. "
                "Start your node (e.g. `npx hardhat node`) or fix RPC_URL."
            ) from e

        self.account = self.w3.eth.account.from_key(settings.DEPLOYER_PRIVATE_KEY.strip())
        self.contract = self._load_contract()
        if self.contract is None:
            raise BlockchainConfigurationError(
                "CredentialRegistry contract is not initialized: set CONTRACT_ADDRESS to the "
                "deployed registry address (checksummed), and ensure "
                "blockchain/artifacts/contracts/CredentialRegistry.sol/CredentialRegistry.json "
                "exists (compile with Hardhat)."
            )

    def _load_contract(self):
        abi_path = (
            Path(__file__).resolve().parents[3]
            / "blockchain"
            / "artifacts"
            / "contracts"
            / "CredentialRegistry.sol"
            / "CredentialRegistry.json"
        )
        if not abi_path.is_file():
            return None

        addr = (settings.CONTRACT_ADDRESS or "").strip()
        if not addr:
            return None

        try:
            checksum = Web3.to_checksum_address(addr)
        except ValueError:
            return None

        with open(abi_path, encoding="utf-8") as f:
            artifact = json.load(f)

        return self.w3.eth.contract(address=checksum, abi=artifact["abi"])

    # Credential bytes32 preimages: use app.services.credential_hash.generate_credential_hash

    @staticmethod
    def normalize_bytes32(value: HexOrBytes32) -> bytes:
        """Accept hex str (0x-prefixed or not) or exactly 32 raw bytes."""
        if isinstance(value, (bytes, bytearray)):
            raw = bytes(value)
            if len(raw) != 32:
                raise ValueError("bytes32 must be exactly 32 bytes")
            return raw
        s = str(value).strip()
        if s.startswith(("0x", "0X")):
            s = s[2:]
        raw = bytes.fromhex(s)
        if len(raw) != 32:
            raise ValueError("hex credential hash must encode exactly 32 bytes")
        return raw

    @staticmethod
    def bytes32_to_hex(credential_hash: bytes) -> str:
        if len(credential_hash) != 32:
            raise ValueError("bytes32 must be exactly 32 bytes")
        return Web3.to_hex(credential_hash)

    # --- Contract calls ---

    def issue_credential(self, credential_hash: HexOrBytes32) -> str:
        """
        issueCredential(bytes32 hash). Returns the transaction hash (0x…).

        Args:
            credential_hash: 32-byte commitment or 64-hex-char string (optional 0x).
        """
        h = self.normalize_bytes32(credential_hash)
        return self._send_signed_transaction(self.contract.functions.issueCredential(h))

    def verify_credential(self, credential_hash: HexOrBytes32) -> bool:
        """
        verifyCredential(bytes32 hash) → bool (true iff status == Valid on-chain).
        """
        h = self.normalize_bytes32(credential_hash)
        return bool(self.contract.functions.verifyCredential(h).call())

    def revoke_credential(self, credential_hash: HexOrBytes32) -> str:
        """revokeCredential(bytes32 hash). Returns the transaction hash."""
        h = self.normalize_bytes32(credential_hash)
        return self._send_signed_transaction(self.contract.functions.revokeCredential(h))

    def _send_signed_transaction(self, contract_function) -> str:
        base_tx = contract_function.build_transaction(
            {
                "from": self.account.address,
                "nonce": self.w3.eth.get_transaction_count(self.account.address),
                "chainId": settings.CHAIN_ID,
            }
        )
        tx = self._finalize_transaction_fees(base_tx)
        signed = self.account.sign_transaction(tx)
        raw_tx = getattr(signed, "rawTransaction", None) or getattr(signed, "raw_transaction", None)
        if raw_tx is None:
            raise Exception("Invalid signed transaction object")
        print("Sending transaction...")
        print("Using raw tx attribute:", type(raw_tx))
        tx_hash = self.w3.eth.send_raw_transaction(raw_tx)
        return tx_hash.hex()

    def _finalize_transaction_fees(self, tx: dict) -> dict:
        """Gas limit + fee fields for legacy (Hardhat) and EIP-1559 networks."""
        tx = dict(tx)
        try:
            gas = self.w3.eth.estimate_gas(tx)
            tx["gas"] = int(gas * 1.2)
        except Exception:
            tx["gas"] = 500_000

        latest = self.w3.eth.get_block("latest")
        base_fee = latest.get("baseFeePerGas")

        if base_fee is not None:
            try:
                priority = self.w3.eth.max_priority_fee
            except Exception:
                priority = Web3.to_wei(1, "gwei")
            tx["maxPriorityFeePerGas"] = priority
            tx["maxFeePerGas"] = base_fee * 2 + priority
            tx.pop("gasPrice", None)
        else:
            if "gasPrice" not in tx:
                try:
                    tx["gasPrice"] = self.w3.eth.gas_price
                except Exception:
                    tx["gasPrice"] = Web3.to_wei(1, "gwei")

        return tx
