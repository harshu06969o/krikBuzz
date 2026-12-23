"""Create local credentials once. Never overwrite user configuration."""

from pathlib import Path
from secrets import token_hex

root = Path(__file__).resolve().parents[2]
for name in ("backend", "frontend"):
    target = root / name / ".env"
    if target.exists():
        continue
    sample = target.parent / ".env.example"
    content = sample.read_text(encoding="utf-8")
    for variable in ("POSTGRES_PASSWORD", "REDIS_PASSWORD"):
        content = content.replace(f"{variable}=\n", f"{variable}={token_hex(24)}\n")
    with target.open("x", encoding="utf-8", newline="\n") as file:
        file.write(content)
    target.chmod(0o600)
