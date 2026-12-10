"""Load local configuration consistently for Uvicorn, CLI and migrations."""

import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
env_file = os.environ.get("APP_ENV_FILE", str(ROOT / ".env"))
if env_file:
    path = Path(env_file)
    load_dotenv(path if path.is_absolute() else ROOT / path, override=False)
