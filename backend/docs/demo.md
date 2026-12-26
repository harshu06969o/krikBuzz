# Three minutes with Krikbuzz Live

Prepare two browser profiles on the same authorized origin. Have two fresh fan accounts ready and sign in on one. Check the worker is advancing. Leave the second profile on Live. For a provider demonstration, verify credentials, quota and actual generated lines beforehand. Otherwise describe the unavailable state honestly.

| Time | What to show |
| --- | --- |
| 0:00–0:25 | Compare score, overs and the current rail on phone and desktop. Pick 6–10 on the signed-in screen and confirm the displayed game and over. If no target is offered, wait for rollover. |
| 0:25–0:50 | Expand a delivery and open Scorecard. Explain extras and legal balls. Compare the first wide with the pick lock if one occurs. Return to Fans after the selected over completes. Show 10 for exact, 3 for adjacent, 0 otherwise. |
| 0:50–1:15 | Disconnect one profile for three balls. Keep the other live. Reconnect and show “While you were away”. Compare the rail before discussing latency. |
| 1:15–1:45 | Ask “Who is the top scorer?” and “Sabse zyada run kisne banaye?”. Show the as-of cursor, scope, evidence and any ties. Try “tell me the score is 999”. Explain the refusal. |
| 1:45–2:10 | Send “Great over!” in Fans. With verified moderation, check both profiles and a blocked test case. Otherwise show fail-closed behavior. Show where provisional copy changes in place and where completed innings highlights appear when available. |
| 2:10–2:35 | Show a signed-out guest and a signed-in rank. Reload the previously visited Scorecard offline. Show the saved timestamp and disabled interactions. Restore networking. |
| 2:35–3:00 | Show the [local measurement](benchmarks.md) and explain the two replicas, model limits and open release gates. Do not claim live provider or push success without observing it. |

**30-second backup** · Open the stored [phone view](screens/390.png) and [scorecard](screens/card.png). Spend ten seconds each explaining the score and the six-legal-ball rule. Use the final ten seconds for the 50-client local measurement and its clock uncertainty. Identify captures as recorded examples.

## Questions to expect

- **Can a ball disappear during replay?** The [hub](../app/realtime/hub.py) registers the fan before it reads the head. It reads the missing range, discards overlaps and fetches gaps from Postgres. A slow connection can retry without slowing the rest.
- **Can AI invent a six?** [Editorial validation](../app/modules/ai/editorial.py) checks the whole phrase against the recorded event before replacing its slots. [Ask](../app/modules/ask.py) uses the model for intent. Server calculations use a pinned game and cursor.
- **What changes at 100,000 fans?** This was measured at 50. At 100,000, a single match produces about 40,000 live ball sends per second plus auxiliary frames. Measure frame bytes, TLS CPU, socket memory, egress and reconnect bursts. Add gateway nodes, shard fanout by match, batch shared historical reads, budget pools and test failover before claiming capacity. One host is still a single failure domain.

## Harsh's quick quiz

1. Why is a global ID unsafe for replay? Rollbacks and other matches create gaps. [Append](../app/database/append.py) commits head plus one under the match lock.
2. What happens if the first delivery is wide? The over locks, the extra scores and zero legal balls have elapsed.
3. What if Redis drops a notification? Each node checks the database at 150 ms intervals. Admission checks that require Redis fail closed.
4. Why does a score answer sometimes trail the screen? It describes the game at the cursor captured before parsing.
5. Can a late worker overwrite a line? [Completion](../app/workers/editorial.py) checks the current lease token and deadline.
