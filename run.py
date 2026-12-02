"""StudyHelp launcher - pick a front-end without remembering long commands.

Usage:
    python run.py web         # HTML/CSS/JS front-end + API on http://127.0.0.1:8000
    python run.py streamlit   # Streamlit app on http://localhost:8501

Both front-ends read the same storage/studyhelp.db and vector_db/ folders, so
accounts and conversations carry over when you switch.
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
PORT = os.getenv("PORT", "8000")

USAGE = """StudyHelp launcher

  python run.py web         Start the HTML/CSS/JS front-end (Flask) on port 8000
  python run.py streamlit   Start the Streamlit app on port 8501

Both can run at the same time and share the same accounts and chat history.
"""


def main() -> int:
    mode = (sys.argv[1] if len(sys.argv) > 1 else "web").lower()

    if mode in {"web", "api", "html"}:
        command = [sys.executable, str(SRC / "api.py")]
        print(f"StudyHelp web front-end: http://127.0.0.1:{PORT}")
        print(f"Health check:            http://127.0.0.1:{PORT}/api/health")
    elif mode in {"streamlit", "st"}:
        command = [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(SRC / "app.py"),
        ]
        print("StudyHelp Streamlit app: http://localhost:8501")
    elif mode in {"help", "-h", "--help"}:
        print(USAGE)
        return 0
    else:
        print(f"Unknown mode: {mode}\n")
        print(USAGE)
        return 1

    try:
        return subprocess.call(command)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
