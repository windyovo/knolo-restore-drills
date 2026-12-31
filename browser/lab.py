"""Interface used by the shared Knolo replay harness; the Chromium runner does the measurement."""
from pathlib import Path
import subprocess
import sys

if __name__ == "__main__":
    subprocess.run(["node", str(Path(__file__).with_name("lab.cjs")), *sys.argv[1:]], check=True)
