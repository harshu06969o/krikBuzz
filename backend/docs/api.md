# Wire examples

Start the stack per [README](../../README.md). Use curl.exe in Windows PowerShell. Every HTTP response carries a fresh X-Request-Id. Example UUIDs below stand for the ID in the matching response header. Probes are public.

## Liveness

```sh
curl -i http://127.0.0.1:3000/api/health
```

HTTP 200 with this exact body, including during a data service outage.

```json
{ "status": "ok" }
```

## Readiness

```sh
curl -i http://127.0.0.1:3000/api/ready
```

HTTP 200 after PostgreSQL SELECT 1 and Redis PING succeed. Simulator age is unknown until step 03.

```json
{ "status": "ready", "postgres": true, "redis": true, "simulatorAgeMs": null }
```

HTTP 503 when either dependency is unavailable.

```json
{
  "error": {
    "code": "NOT_READY",
    "message": "Dependencies unavailable",
    "requestId": "f3d5c0e6-6cb0-47d9-bc45-a4acb0223976"
  }
}
```

## Unknown routes

```sh
curl -i -H "Accept: text/html" http://127.0.0.1:3000/api/unknown
curl -i http://127.0.0.1:3000/ws
```

Both return HTTP 404 JSON. Browser navigation outside reserved prefixes can load the SPA.

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Route not found",
    "requestId": "20fd8766-0d66-45cf-aa73-99848b3685e9"
  }
}
```

## Transport probe

```sh
node -e "const s=new WebSocket('ws://127.0.0.1:3000/ws/health');s.onmessage=e=>console.log(e.data);s.onclose=e=>console.log(e.code)"
```

A valid upgrade returns HTTP 101, one text frame `{"status":"ok"}`, then close code 1000. A browser Origin must match PUBLIC_ORIGIN. CLI clients may omit Origin. An unsupported upgrade path or rejected Origin gets HTTP 400 with this error shape.

```json
{
  "error": {
    "code": "UPGRADE_REJECTED",
    "message": "Upgrade rejected",
    "requestId": "75ff2c24-ec23-46c2-a6e9-4a2ac0d9c5a4"
  }
}
```

Match sockets and replay start in step 04. The probe makes no claim about live match data.

## Identity

POST /api/auth/signup with JSON `{"name":"Sky","email":"sky@example.test","password":"<unique private password>"}` returns 201. POST /api/auth/login with only email and password returns 200. Both return `{"token":"<opaque>","user":{"id":"<uuid>","name":"Sky","email":"sky@example.test","role":"fan"}}`. Send `Authorization: Bearer <opaque>` to GET /api/auth/me for the user object and POST /api/auth/logout for 204. Bad credentials or an invalid session return 401, duplicate email 409, malformed fields 422 and throttling 429. Requests with an Origin must exactly match PUBLIC_ORIGIN.
