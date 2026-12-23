import json
from pathlib import Path

from app.config.settings import load_settings
from app.main import create_app

target = Path(__file__).resolve().parents[2] / "frontend" / "openapi.json"
target.write_text(
    json.dumps(create_app(load_settings()).openapi(), indent=2) + "\n",
    encoding="utf-8",
    newline="\n",
)
