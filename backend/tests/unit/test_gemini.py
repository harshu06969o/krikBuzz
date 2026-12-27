import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

import pytest
from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import SecretStr

from app.config.settings import Settings
from app.modules.ai.editorial import Selections
from app.modules.ai.provider import Gemini
from app.workers.editorial import cooldown


@pytest.mark.parametrize("status", [200, 403, 404, 429])
async def test_sdk_loopback(
    status: int,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GOOGLE_GENAI_USE_VERTEXAI", raising=False)
    cfg = Settings(
        app_env="test",
        database_url=SecretStr("postgresql://a:dummy@localhost/test"),
        redis_url=SecretStr("redis://:dummy@localhost"),
        gemini_api_key=SecretStr("synthetic-key"),
        gemini_model=" models/gemini-3.5-flash-lite ",
    )
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            pass

        def do_POST(self) -> None:
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append(data["generationConfig"]["responseMimeType"])
            body = (
                {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [{"text": json.dumps({"choices": ["0:A"]})}],
                            }
                        }
                    ]
                }
                if status == 200
                else {"error": {"code": status, "message": "private-marker"}}
            )
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

    client = genai.Client
    with HTTPServer(("127.0.0.1", 0), Handler) as server:

        def local(*, api_key: str, http_options: types.HttpOptions) -> genai.Client:
            http_options.base_url = f"http://127.0.0.1:{server.server_port}"
            return client(api_key=api_key, http_options=http_options)

        monkeypatch.setattr(genai, "Client", local)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            if status == 200:
                reply = await Gemini(cfg).generate("private-prompt", Selections)
                assert reply.choices == ["0:A"]
            else:
                with pytest.raises(APIError) as error:
                    await Gemini(cfg).generate("private-prompt", Selections)
                assert cooldown(error.value) == (60 if status == 429 else 300)
        finally:
            server.shutdown()
            thread.join()
    assert requests == ["application/json"]
    out = capsys.readouterr().out
    assert "private-" not in out and "synthetic-key" not in out
    if status != 200:
        assert json.loads(out)["http"] == status
