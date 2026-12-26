"""Independent process. Only internal probes run until job handlers are added."""

import uvicorn

from app.config.settings import load_settings
from app.main import create_app


def main() -> None:
    uvicorn.run(
        create_app(load_settings(), worker=True),
        host="127.0.0.1",
        port=8001,
        ws="none",
        access_log=False,
        proxy_headers=False,
        timeout_graceful_shutdown=8,
    )


if __name__ == "__main__":
    main()
