import subprocess
import sys
from pathlib import Path

survey_dir = Path(__file__).resolve().parent / "producttrialsurvey"
script = survey_dir / "pre.py"
sys.exit(subprocess.call([sys.executable, str(script)] + sys.argv[1:], cwd=str(survey_dir)))
