import subprocess
import sys
from pathlib import Path

feedback_dir = Path(__file__).resolve().parent / "producttrialfeedback"
script = feedback_dir / "main.py"
sys.exit(subprocess.call([sys.executable, str(script)] + sys.argv[1:], cwd=str(feedback_dir)))
