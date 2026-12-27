// Public probes only, explicitly started by the operator.
import process from "node:process";
import { setTimeout as wait } from "node:timers/promises";
const base = process.env.BASE_URL;
if (!base) throw Error("Provide the authorized BASE_URL");
const end = Date.now() + Number(process.env.MINUTES ?? 30) * 60000;
let previous = -1;
do {
  try {
    const read = async (path) => {
      const r = await fetch(base + path, {
        signal: AbortSignal.timeout(5000),
        redirect: "error",
      });
      if (!r.ok) throw Error();
      return r.json();
    };
    const [ready, s] = await Promise.all([
      read("/api/ready"),
      read("/api/matches/demo"),
    ]);
    const recent = s.recentBalls ?? [];
    const generated = recent.filter((ball) => ball.commentaryStatus === "ready");
    console.log(
      JSON.stringify({
        utc: new Date(),
        lastSeq: s.lastSeq,
        age: ready.simulatorAgeMs,
        advancing: s.lastSeq > previous,
        recentBalls: recent.length,
        commentaryReady: generated.length,
        lastCommentarySeq: generated.at(-1)?.seq ?? null,
      }),
    );
    if (s.lastSeq <= previous || ready.simulatorAgeMs > 7500)
      process.exitCode = 1;
    previous = s.lastSeq;
  } catch {
    console.log(JSON.stringify({ utc: new Date(), healthy: false }));
    process.exitCode = 1;
  }
  await wait(15000);
} while (Date.now() < end);
