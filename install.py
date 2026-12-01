"""Install dependencies, run the tests, and build the PyInstaller binary."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "secure-software-tool"


def run(*cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


def main():
    if sys.prefix == sys.base_prefix:
        print("WARNING: not running inside a virtual environment.", flush=True)

    run(sys.executable, "-m", "pip", "install", "-r", "requirements.txt")

    # Run the test suite automatically after every `git pull`.
    if (ROOT / ".git").exists():
        subprocess.run(["git", "config", "core.hooksPath", ".githooks"], cwd=ROOT)

    run(sys.executable, "-m", "pytest", "-q")

    run(
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile",
        "--name", NAME,
        "--paths", str(ROOT),
        "--hidden-import", "transformers.pipelines",
        "--collect-all", "transformers",
        "--collect-data", "tokenizers",
        "--copy-metadata", "torch",
        "--copy-metadata", "tokenizers",
        "--copy-metadata", "safetensors",
        "--copy-metadata", "huggingface_hub",
        "--copy-metadata", "accelerate",
        "--copy-metadata", "pyyaml",
        "--copy-metadata", "regex",
        "--copy-metadata", "requests",
        "--copy-metadata", "tqdm",
        "--copy-metadata", "numpy",
        "--copy-metadata", "packaging",
        "--copy-metadata", "filelock",
        "main.py",
    )

    exe = ROOT / "dist" / (NAME + (".exe" if sys.platform == "win32" else ""))
    print(f"\nBuilt binary: {exe}")
    print(f"Example: {exe} data/docker-cis-v0.pdf data/docker-cis-v1.pdf")


if __name__ == "__main__":
    main()
