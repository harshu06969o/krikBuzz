import { Voice } from './Voice';
import { useState } from 'react';
import { Sparkles, ArrowUp, Trash2 } from 'lucide-react';
import { request, root, type Types } from './live';
export function Ask({ online, evidence }: { online: boolean; evidence: (seq: number) => void }) {
  const [q, edit] = useState('');
  const [busy, set] = useState(false);
  const [error, show] = useState('');
  const [history, save] = useState<{ q: string; r: Types['Answer'] }[]>([]);
  async function submit() {
    set(true);
    show('');
    try {
      const r = await request<Types['Answer']>(root + '/ask', '', { question: q });
      save((old) => [{ q, r }, ...old].slice(0, 15));
      edit('');
    } catch (e) {
      show(e instanceof Error ? e.message : 'Could not answer.');
    } finally {
      set(false);
    }
  }
  return (
    <section className="panel ask">
      <div className="split">
        <h2>
          <Sparkles /> Ask the match
        </h2>
        {history.length > 0 && (
          <button aria-label="Clear history" onClick={() => save([])}>
            <Trash2 />
          </button>
        )}
      </div>
      <p className="muted">Answers come from this game’s recorded deliveries.</p>
      <form
        className="compose"
        onSubmit={(e) => {
          e.preventDefault();
          void submit();
        }}
      >
        <input
          aria-label="Question"
          value={q}
          maxLength={180}
          disabled={busy}
          onChange={(e) => edit(e.target.value)}
          placeholder="Ask about the score, players or overs"
        />
        <button
          className="primary"
          disabled={busy || !online || !q.trim()}
          aria-label="Submit question"
        >
          <ArrowUp />
        </button>
      </form>
      <Voice edit={edit} answer={history[0]?.r.answer ?? ''} online={online && !busy} />
      <div className="suggest">
        {[
          'Who is the top scorer?',
          'Sabse zyada run kisne banaye?',
          'Last 6 legal balls',
          'Last wicket',
          'Runs needed',
        ].map((x) => (
          <button key={x} disabled={busy} onClick={() => edit(x)}>
            {x}
          </button>
        ))}
      </div>
      <p role="status">{busy ? 'Checking the scorebook…' : error}</p>
      {error && (
        <button disabled={!online || busy} onClick={() => void submit()}>
          Retry
        </button>
      )}
      {history.map(({ q: asked, r }, i) => (
        <article key={i}>
          <small>{asked}</small>
          <h3>{r.answer}</h3>
          <small>
            {r.scope} · As of #{r.asOfSeq} {r.mode === 'exact' ? '· Exact question' : ''}
          </small>
          {r.evidence.length > 0 && (
            <details>
              <summary>Show evidence</summary>
              {r.evidence.map((n) => (
                <button key={n} onClick={() => evidence(n)}>
                  #{n}
                </button>
              ))}
            </details>
          )}
        </article>
      ))}
    </section>
  );
}
