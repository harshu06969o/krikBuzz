import { useEffect, useState } from 'react';
import { ArrowDown, ChevronDown, Clock3, Radio } from 'lucide-react';
import { range, merge, useLive, type Ball, type Snap, type Types } from './live';

export function Crest({ side }: { side: number }) {
  return (
    <svg aria-hidden="true" className="crest" viewBox="0 0 56 56">
      {side === 1 ? (
        <>
          <path fill="#68e9d7" d="M3 9 44 4 53 40 24 31z" />
          <path fill="#089789" d="m3 9 31 11L44 4 24 31z" />
          <path fill="#a2fff2" d="m44 4-10 16 19 20z" />
          <path d="M25 31 Q25 45 10 39T7 52" fill="none" stroke="#68e9d7" strokeWidth="3" />
        </>
      ) : (
        <>
          <path fill="#ff885b" d="m5 15 47-12-11 40A17 17 0 1 1 15 22l18-11z" />
          <circle cx="25" cy="35" r="11" fill="#192b40" />
          <path d="m25 23 3 9 9 3-9 3-3 9-3-9-9-3 9-3z" fill="#ffcd7a" />
        </>
      )}
    </svg>
  );
}
export function name(s: Snap, id: string) {
  return s.roster.find((p) => p.playerId === id)?.name ?? id;
}
export function team(s: Snap, n: number) {
  return s.roster.find((p) => p.side === n)?.team;
}
const overs = (n: number) => Math.floor(n / 6) + '.' + (n % 6);
function mark(b: Ball) {
  return b.wicket ? 'W' : b.extraType === 'wide' ? 'Wd' : b.extraType ? 'Nb' : b.runs || '•';
}
function chip(b: Ball) {
  return b.wicket ? 'out' : b.extras ? 'extra' : b.runs >= 4 ? 'big' : '';
}
function rail(rows: Ball[]) {
  return (
    <div className="rail">
      {rows.map((b) => (
        <span key={b.seq} className={chip(b)}>
          {mark(b)}
        </span>
      ))}
      {Array.from({ length: 6 - rows.filter((b) => b.legal).length }, (_, i) => (
        <span key={'e' + i} className="empty" />
      ))}
    </div>
  );
}
export function Hero({ s }: { s: Snap }) {
  const { score: x, scorecard: c } = s;
  const previous = s.gameHistory[0];
  const [announcement, set] = useState('');
  useEffect(() => {
    const t = setTimeout(() => set(team(s, s.innings) + ' ' + x.runs + ' for ' + x.wickets), 1300);
    return () => clearTimeout(t);
  }, [s, x]);
  return (
    <>
      <div className="sr" aria-live="polite">
        {announcement}
      </div>
      {previous &&
        s.lastSeq - previous.firstSeq <
          previous.scorecards.reduce((n, i) => n + i.legalBalls + i.noBalls + i.wides, 0) + 4 && (
          <p className="callout">
            Last game ·{' '}
            {previous.result === 'tie'
              ? 'Match tied'
              : team(s, previous.result === 'chased' ? 2 : 1) + ' won'}
          </p>
        )}
      <section className="hero">
        <div className="duel">
          <Crest side={s.innings} />
          <div>
            <small>Batting · Innings {s.innings}</small>
            <h1>{team(s, s.innings)}</h1>
          </div>
          <div className="rival">
            <small>Versus</small>
            <b>{team(s, 3 - s.innings)}</b>
          </div>
          <Crest side={3 - s.innings} />
        </div>
        <div className="score">
          {x.runs}
          <i>/</i>
          {x.wickets}{' '}
          <span>
            {x.overs} <em>/ 5 ov</em>
          </span>
        </div>
        <p className="equation">
          {s.target ? (
            <>
              Need <strong>{s.target - x.runs}</strong> from <strong>{30 - x.legalBalls}</strong>{' '}
              balls
            </>
          ) : (
            <>Setting the target · {30 - x.legalBalls} balls left</>
          )}
        </p>
        <div className="metrics">
          <span>
            Run rate <b>{x.runRate?.toFixed(2) ?? '—'}</b>
          </span>
          <span>
            Required <b>{x.requiredRate?.toFixed(2) ?? '—'}</b>
          </span>
          <span>
            Target <b>{s.target ?? '—'}</b>
          </span>
        </div>
      </section>
      <section className="panel players">
        <table>
          <thead>
            <tr>
              <th>At the crease</th>
              <th>R</th>
              <th>B</th>
              <th>4s</th>
              <th>6s</th>
              <th>SR</th>
            </tr>
          </thead>
          <tbody>
            {[c.striker, c.nonStriker].map((id, i) => {
              const p = c.batting[id]!;
              return (
                <tr key={id}>
                  <th>
                    {name(s, id)}
                    {i === 0 && <strong aria-label="On strike"> *</strong>}
                  </th>
                  <td>{p.runs}</td>
                  <td>{p.balls}</td>
                  <td>{p.fours}</td>
                  <td>{p.sixes}</td>
                  <td>{p.balls ? ((100 * p.runs) / p.balls).toFixed(1) : '—'}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <div className="bowling">
          <span className="seam" />
          <b>{name(s, c.bowler)}</b>
          <small>Bowling</small>
          <span>
            {c.bowling[c.bowler]?.wickets}–{c.bowling[c.bowler]?.runs} (
            {overs(c.bowling[c.bowler]!.legalBalls)})
          </span>
        </div>
      </section>
    </>
  );
}

export function Strip({ s }: { s: Snap }) {
  const rows = s.recentBalls.filter((b) => b.gameId === s.gameId && b.innings === s.innings);
  const n = Math.floor(s.score.legalBalls / 6) + 1;
  return (
    <section className="panel strip">
      {[n, n - 1]
        .filter((i) => i > 0)
        .map((i) => {
          const group = rows.filter((b) => b.over === i);
          return (
            <div key={i}>
              <div className="split">
                <b>
                  {i === n ? 'This over' : 'Last over'} · {i}
                </b>
                <small>{group.reduce((a, b) => a + b.runs, 0)} runs</small>
              </div>
              {rail(group)}
            </div>
          );
        })}
    </section>
  );
}

export function Detail({ s, b }: { s: Snap; b: Ball }) {
  return (
    <details className="event" id={'ball-' + b.seq}>
      <summary>
        <span className="label">
          {b.over - 1}.{b.legalBallNumber ?? '–'}
        </span>
        <span className={'chip ' + chip(b)}>{mark(b)}</span>
        <span>
          <b>
            {name(s, b.bowler)} to {name(s, b.striker)}
          </b>
          <span className="line">{b.commentary}</span>
          <small>
            {b.commentaryStatus === 'ready' ? 'AI commentary' : 'Provisional'} ·{' '}
            {new Date(b.createdAt).toLocaleTimeString()}
          </small>
        </span>
        <ChevronDown size={16} />
      </summary>
      <p>
        Delivery #{b.seq} · Innings {b.innings} · {b.legal ? 'Legal' : 'Extra'} · {b.batRuns} off
        bat · {b.extras} extras · Score {b.scoreAfter.runs}/{b.scoreAfter.wickets}
      </p>
    </details>
  );
}

export function Feed({ s }: { s: Snap }) {
  const rows = useLive((x) => x.rows);
  const active = useLive((x) => x.status === 'Live');
  const [filter, choose] = useState('All');
  const [older, save] = useState<Ball[]>([]);
  const [error, show] = useState(false);
  const [cut, freeze] = useState(0);
  const [busy, loading] = useState(false);
  useEffect(() => {
    const scroll = () => {
      if (window.scrollY > 280) freeze((prev) => prev || useLive.getState().snap?.lastSeq || 0);
      else freeze(0);
    };
    window.addEventListener('scroll', scroll);
    return () => window.removeEventListener('scroll', scroll);
  }, []);
  const source = older.length ? older : rows;
  const visible = source.filter(
    (b) =>
      (!cut || b.seq <= cut) &&
      (filter === 'All' ||
        (filter === 'Wickets' ? b.wicket : filter === 'Extras' ? b.extras : b.batRuns >= 4)),
  );
  const groups = new Map<string, Ball[]>();
  for (const b of [...visible].reverse()) {
    const key = [b.gameId, b.innings, b.over].join('/');
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key)!.push(b);
  }
  async function more() {
    const end = source[0]!.seq - 1;
    loading(true);
    try {
      save(merge([], await range(Math.max(0, end - 60), end), (b) => b.seq));
      show(false);
    } catch {
      show(true);
    } finally {
      loading(false);
    }
  }
  return (
    <section className="panel feed" id="feed">
      <div className="split">
        <h2>
          <Radio /> Commentary
        </h2>
        {(older.length > 0 || (cut > 0 && cut < s.lastSeq)) && (
          <button
            className="pill"
            onClick={() => {
              save([]);
              freeze(0);
              document.getElementById('feed')?.scrollIntoView();
            }}
          >
            Latest {cut ? s.lastSeq - cut + ' new' : ''}
          </button>
        )}
      </div>
      <div className="filters">
        {['All', 'Boundaries', 'Wickets', 'Extras'].map((f) => (
          <button key={f} aria-pressed={filter === f} onClick={() => choose(f)}>
            {f}
          </button>
        ))}
      </div>
      {!visible.length && <p className="muted">No matching deliveries yet.</p>}
      {[...groups].map(([key, group], i) => {
        const b = group[0]!,
          all = source.filter(
            (x) =>
              x.gameId === b.gameId &&
              x.innings === b.innings &&
              x.over === b.over &&
              (!cut || x.seq <= cut),
          );
        return (
          <details className="over" key={key} open={i === 0}>
            <summary>
              <span>
                Innings {b.innings} · Over {b.over}
              </span>
              <small>{all.reduce((n, x) => n + x.runs, 0)} runs</small>
            </summary>
            {group.map((x) => (
              <Detail key={x.seq} s={s} b={x} />
            ))}
          </details>
        );
      })}
      {error && <p>Could not load older balls.</p>}
      {(source[0]?.seq ?? 0) > 1 && (
        <button className="plain" disabled={busy || !active} onClick={() => void more()}>
          <ArrowDown />
          Earlier deliveries
        </button>
      )}
    </section>
  );
}

export function Scorecard({ s, evidence }: { s: Snap; evidence: (seq: number) => void }) {
  const [id, select] = useState('current');
  const games = [
    { id: 'current', cards: [...s.completedInnings, s.scorecard], reports: s.reports },
    ...s.gameHistory.map((g) => ({ id: g.gameId, cards: g.scorecards, reports: g.reports })),
  ];
  const options = games.flatMap((g) =>
    g.cards.map((c) => ({ key: g.id + '-' + c.innings, card: c, report: g.reports[c.innings] })),
  );
  const item = options.find((i) => i.key === id) ?? options[s.innings - 1]!;
  const c = item.card;
  return (
    <section className="panel card">
      <div className="split">
        <h2>Scorecard</h2>
        <select
          aria-label="Choose innings"
          value={item.key}
          onChange={(e) => select(e.target.value)}
        >
          {options.map((o) => (
            <option key={o.key} value={o.key}>
              {o.key.startsWith('current') ? 'Live game' : 'Last game'} · {team(s, o.card.innings)}
            </option>
          ))}
        </select>
      </div>
      <h3>
        {team(s, c.innings)} · {c.runs}/{c.wickets} ({overs(c.legalBalls)})
      </h3>
      {item.report ? (
        <Report report={item.report} evidence={evidence} />
      ) : (
        c !== s.scorecard && (
          <p className="muted">
            <Clock3 /> Highlights pending
          </p>
        )
      )}
      <table>
        <thead>
          <tr>
            <th>Batting</th>
            <th>R</th>
            <th>B</th>
            <th>4s</th>
            <th>6s</th>
            <th>SR</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(c.batting)
            .sort(([a], [b]) => a.localeCompare(b, undefined, { numeric: true }))
            .map(([k, p]) => (
              <tr key={k}>
                <th>
                  {name(s, k)}
                  <small>
                    {p.bowledBy
                      ? 'b ' + name(s, p.bowledBy)
                      : p.balls || c.striker === k || c.nonStriker === k
                        ? 'Not out'
                        : 'Did not bat'}
                  </small>
                </th>
                <td>{p.runs}</td>
                <td>{p.balls}</td>
                <td>{p.fours}</td>
                <td>{p.sixes}</td>
                <td>{p.balls ? ((100 * p.runs) / p.balls).toFixed(1) : '—'}</td>
              </tr>
            ))}
        </tbody>
      </table>
      <p>
        Extras {c.wides + c.noBalls} · {c.wides} wides · {c.noBalls} no-balls
      </p>
      <table>
        <thead>
          <tr>
            <th>Bowling</th>
            <th>O</th>
            <th>R</th>
            <th>W</th>
            <th>Eco</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(c.bowling).map(([k, p]) => (
            <tr key={k}>
              <th>{name(s, k)}</th>
              <td>{overs(p.legalBalls)}</td>
              <td>{p.runs}</td>
              <td>{p.wickets}</td>
              <td>{p.legalBalls ? ((p.runs * 6) / p.legalBalls).toFixed(2) : '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <h3>Fall of wickets</h3>
      <p>
        {c.falls
          .map(
            (f, i) =>
              f.runs + '–' + (i + 1) + ' ' + name(s, f.playerId) + ' (' + overs(f.legalBalls) + ')',
          )
          .join(' · ') || 'No wickets yet.'}
      </p>
    </section>
  );
}
function Report({
  report,
  evidence,
}: {
  report: Types['Summary'];
  evidence: (seq: number) => void;
}) {
  return (
    <div className="report">
      <strong>{report.body}</strong>
      {report.highlights.map((h) => (
        <p key={h.text}>
          {h.text} <button onClick={() => evidence(h.refs[0]!)}>Evidence</button>
        </p>
      ))}
    </div>
  );
}
