# Wire examples

Start the stack per [README](../../README.md). Use curl.exe in Windows PowerShell. Every HTTP response carries a fresh X-Request-Id. Example UUIDs below stand for the ID in the matching response header. Probes are public.

## Liveness

For [Render and Vercel](render-vercel.md), replace the local HTTP host in these examples with the Render HTTPS origin. Use the Render host for WSS and the Vercel production origin for the browser Origin header. Paths and payloads are unchanged.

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

HTTP 200 requires PostgreSQL, Redis and a fresh scheduled demo delivery.

```json
{ "status": "ready", "postgres": true, "redis": true, "simulatorAgeMs": 120 }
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

The transport probe is separate from the live match socket.

## Identity

POST /api/auth/signup with JSON `{"name":"Sky","email":"sky@example.test","password":"<unique private password>"}` returns 201. POST /api/auth/login with only email and password returns 200. Both return `{"token":"<opaque>","user":{"id":"<uuid>","name":"Sky","email":"sky@example.test","role":"fan"}}`. Send `Authorization: Bearer <opaque>` to GET /api/auth/me for the user object and POST /api/auth/logout for 204. Bad credentials or an invalid session return 401, duplicate email 409, malformed fields 422 and throttling 429. Requests with an Origin must exactly match PUBLIC_ORIGIN.

## Match and socket

GET /api/matches, /api/matches/demo, /api/matches/demo/games?before=100 and /api/matches/demo/balls?since=0. Games are newest first with before exclusive on firstSeq. POST /api/matches/demo/simulate with admin Bearer and {} returns one ball. Readiness requires a scheduled tick within 7500 ms.

Connect /ws?matchId=demo&since=0 for full replay or omit since for live only. Only type ball advances seq. A future cursor gets HTTP 409 FUTURE_CURSOR with error.lastSeq. Fetch a fresh snapshot and resume from lastSeq. Reconnect after 1012/1013 with jitter and the last applied cursor. Refresh chat and leaderboard independently after connecting.

POST /api/matches/demo/predictions with Bearer and {"innings":1,"over":1,"bucket":"0-5","gameId":"<uuid>"}. gameId optional. 201 returns prediction and serverTime. 409 returns current gameId and eligiblePrediction. GET /api/matches/demo/leaderboard is public. GET /api/matches/demo/predictions adds private viewer and picks. Both include previous and support ?gameId=. A leaderboard frame invalidates cached ranks.

## Chat

POST /api/matches/demo/chat requires Bearer and JSON such as `{"text":"What a six!","clientMessageId":"09ba75b5-482b-4e0b-af10-ace10c795faf"}`. Reuse the optional UUID for a retry. Different text under that ID conflicts. HTTP 201 and the chat frame share type, id, matchId, userId, name, text and createdAt. GET /api/matches/demo/chat?since=0 returns messages in ascending order and hasMore. Advance since to the last chat ID and deduplicate by ID. Invalid or blocked candidates return 422. Rate and availability errors return 429 or 503 with Retry-After.

## Ask, editorial and device alerts

```sh
base=http://127.0.0.1:3000
curl -fsS "$base/api/matches/demo"
curl -fsS "$base/api/matches/demo/balls?since=0"
curl -fsS "$base/api/matches/demo/ask" -H 'Content-Type: application/json' -d '{"question":"Who is the top scorer?"}'
curl -fsS "$base/api/matches/demo/ask" -H 'Content-Type: application/json' -d '{"question":"Sabse zyada run kisne banaye?"}'
```

Ask returns answer, intent, scope, gameId, asOfSeq, evidence (delivery sequences), mode and refused. Modes are model, exact and guard. Refusals contain no invented statistic. Use evidence seq minus one as the exclusive balls cursor. Inspect the [wire schema](../../frontend/openapi.json) for full fields.

Raw WebSocket example, Node 24, no credentials. Replace the origin with the approved HTTPS origin for WSS.

```js
const origin = 'http://127.0.0.1:3000'
const snapshot = await (await fetch(origin + '/api/matches/demo')).json()
let cursor = snapshot.lastSeq
const url = new URL('/ws?matchId=demo&since=' + cursor, origin)
url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
const socket = new WebSocket(url)
socket.onmessage = ({data}) => {
  const event = JSON.parse(data)
  if (event.type === 'commentary') console.log('Update row', event.ballSeq)
  if (event.type !== 'ball' || event.seq <= cursor) return
  if (event.seq !== cursor + 1) return socket.close()
  cursor = event.seq
  console.log('Applied', cursor)
}
```

GET /api/matches/demo/push gives public configuration. With a user gesture, browser permission and Bearer, POST the subscription endpoint, p256dh and auth to the same path. POST the endpoint to /api/matches/demo/push/unsubscribe to remove it. Keep subscription material private.
