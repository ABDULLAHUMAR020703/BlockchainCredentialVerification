"""
deploy_contracts.py
Orchestrates Hardhat contract compilation and deployment from Python.
"""

import subprocess
import sys
from pathlib import Path


BLOCKCHAIN_DIR = Path(__file__).resolve().parents[1] / "blockchain"


def run(cmd: list[str], cwd: Path = BLOCKCHAIN_DIR):
    """Run a shell command and stream output."""
    result = subprocess.run(cmd, cwd=str(cwd), shell=True)
    if result.returncode != 0:
        print(f"❌ Command failed: {' '.join(cmd)}")
        sys.exit(1)


def main():
    print("📦 Installing blockchain dependencies …")
    run(["npm", "install"])

    print("\n🔨 Compiling contracts …")
    run(["npx", "hardhat", "compile"])

    network = sys.argv[1] if len(sys.argv) > 1 else "localhost"
    print(f"\n🚀 Deploying to {network} …")
    run(["npx", "hardhat", "run", "scripts/deploy.js", "--network", network])

    print("\n✅ Deployment complete.")


if __name__ == "__main__":
    main()
