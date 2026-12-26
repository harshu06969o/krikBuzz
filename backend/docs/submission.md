# Krikbuzz Live · submission draft

A replayable five-over cricket match with live scorecards, next-over predictions, moderated fan chat and questions grounded in recorded deliveries. Two API replicas serve a mobile-first React app. The local 50-client benchmark received every one of 3,600 expected live frames, with 60.5 ms maximum measured delay and 11 ms clock uncertainty. [Measurement and failed first run](benchmarks.md).

**Local candidate only. Hold public submission.** The configured Git remote has not been verified to contain the release. No public match URL or deployed SHA has been verified. Attach the reviewed source ZIP where permitted. Add judge-accessible links only after authorized publication and independent access checks.

## Evidence against the event requirements

Proven means observed locally at the recorded revision. Partial means an implementation exists but an end-to-end check remains. No bonus score assumed.

| Gate | State | Evidence and gaps |
| --- | --- | --- |
| M1 identity and admin | Proven locally | [Auth](../app/modules/auth.py), [tests](../tests/integration/test_identity.py), private CLI, revocation, fan 403, anonymous 401 |
| M2 scoring and continuity | Proven locally | [Reference scorer](../tests/unit/test_reference.py), 100 generated games, restart, 320 replay positions, cadence and rollback |
| M3 sockets | Proven locally | [50 × 72](evidence/native-audit.json) over 180 seconds with rollover. Public network blocked. [First run failed](evidence/audit.json) with divergent clocks |
| M4 predictions | Proven locally | [Contention](../tests/integration/test_picks.py), 1 of 25 accepted, both lock orders, 10/3/0 and [two browser profiles](../../frontend/tests/journeys.spec.ts) |
| M5 chat | Partial | [Tests](../tests/integration/test_chat.py) cover accepted frames with provider doubles, rejection and 429. Real approval, language error rates and full timed expiry pending |
| M6 model and Ask | Partial | [52 fixtures](../tests/unit/test_ask.py) and [lease tests](../tests/integration/test_editorial.py). No real-model accuracy, cost, coverage or backlog measurement |
| M7 mobile and engineering | Partial | [320](screens/320.png), [390](screens/390.png), [768](screens/768.png), [1440](screens/1440.png), [zoom](screens/zoom.png), keyboard and automated accessibility. Physical devices, manual screen-reader review, remote CI, sustained memory profiling and Docker rollout pending |
| G1 | Blocked | No explicit mapping confirmed in the supplied brief |
| G2 | Partial | Three evidence-backed highlights including wicketless innings exercised with fixtures. Live generated summary pending |
| Replica bonus | Proven locally | Two Uvicorn nodes behind Caddy, WSS reconnect, node interruption, shared rate limit and Redis restart |
| Offline bonus | Proven locally | Browser offline reload and return with saved public scorecard |
| Voice and push bonuses | Partial | [Voice](../../frontend/src/features/match/Voice.tsx), [push tests](../tests/integration/test_push.py). Actual device permission, speech and background notification receipt blocked |
| Hosted release | Blocked | No approved host, DNS, quota or public credentials. Deployment, 30-minute observation, judge access and final hosted load run outstanding |

Built with AI coding assistance. The match and teams are fictional. Gemini integration covers moderation, commentary, highlights and intent parsing. No live model calls were made for the reported results. No additional disclosure form was identified in the supplied material. Verify organizer requirements before submission.

See [walkthrough](demo.md), [architecture and attribution](architecture.md), [API](api.md), [test report](benchmarks.md) and [release runbook](deployment.md). Obtain explicit authority before public hosting, spending, pushing, tagging or submitting.
