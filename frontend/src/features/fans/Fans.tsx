import { useEffect, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import type { components } from '../../services/api';
import styles from './Fans.module.css';

type API = components['schemas'];
type Rank = { rank: number; name: string; userId: string; points: number };
type Board = {
  leaderboard: Rank[];
  viewer?: Rank | null;
  previous?: { leaderboard: Rank[]; viewer?: Rank | null } | null;
  picks?: { innings: number; over: number; bucket: string }[];
};
const root = '/api/matches/demo';
async function request<T>(path: string, token = '', data?: unknown): Promise<T> {
  const response = await fetch(path, {
    cache: 'no-store',
    signal: AbortSignal.timeout(7000),
    headers: {
      ...(token ? { Authorization: 'Bearer ' + token } : {}),
      ...(data ? { 'Content-Type': 'application/json' } : {}),
    },
    ...(data ? { method: 'POST', body: JSON.stringify(data) } : {}),
  });
  if (!response.ok)
    throw new Error(
      (
        {
          401: 'Sign in again.',
          409: 'Already used or the over changed.',
          422: 'Check your input and keep chat friendly.',
          429: 'Please wait before trying again.',
          503: 'Service unavailable. Try again shortly.',
        } as Record<number, string>
      )[response.status] ?? 'Request failed.',
    );
  return response.status === 204 ? (undefined as T) : await response.json();
}

export function MessageText({ text }: { text: string }) {
  return <span>{text}</span>;
}

export function Fans() {
  const cache = useQueryClient();
  const [me, setMe] = useState<API['Identity']>();
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [signup, setSignup] = useState(false);
  const [draft, setDraft] = useState('');
  const draftId = useRef(crypto.randomUUID());
  const [messages, setMessages] = useState<API['Message'][]>([]);
  const snapshot = useQuery({ queryKey: ['demo'], queryFn: () => request<API['Snapshot']>(root) });
  const board = useQuery({
    queryKey: ['ranks', me?.user.id ?? 'public'],
    queryFn: () => request<Board>(root + (me ? '/predictions' : '/leaderboard'), me?.token),
  });
  const game = snapshot.data;
  const target = game?.eligiblePrediction;
  const pick = board.data?.picks?.find(
    (p) => p.innings === target?.innings && p.over === target?.over,
  );
  useEffect(() => {
    let done = false,
      timer = 0,
      socket: WebSocket | undefined,
      lastChat = 0;
    function add(batch: API['Message'][]) {
      if (done || !batch.length) return;
      setMessages((previous) =>
        [...new Map([...previous, ...batch].map((m) => [m.id, m])).values()]
          .sort((a, b) => a.id - b.id)
          .slice(-60),
      );
    }
    async function recover() {
      for (;;) {
        const page = await request<API['app__modules__chat__History']>(
          root + '/chat?since=' + lastChat,
        );
        if (done) return;
        add(page.messages);
        lastChat = page.messages.at(-1)?.id ?? lastChat;
        if (!page.hasMore) return;
      }
    }
    function refresh(key: string) {
      void cache.invalidateQueries({ queryKey: [key] });
    }
    function connect() {
      if (done) return;
      const url = new URL('/ws?matchId=demo', location.href);
      url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
      const ws = (socket = new WebSocket(url));
      ws.onopen = () => {
        refresh('demo');
        refresh('ranks');
        void recover().catch(() => ws.close());
      };
      ws.onmessage = ({ data }) => {
        if (done) return;
        const frame = JSON.parse(data);
        if (frame.type === 'chat') add([frame]);
        if (frame.type === 'leaderboard') refresh('ranks');
        if (frame.type === 'ball') {
          const snap = cache.getQueryData<API['Snapshot']>(['demo']);
          if (
            !snap ||
            frame.seq !== snap.lastSeq + 1 ||
            snap.gameId !== frame.gameId ||
            snap.innings !== frame.innings ||
            frame.legalBallNumber === 6 ||
            frame.scoreAfter.wickets === 10 ||
            (snap.target && frame.scoreAfter.runs >= snap.target) ||
            (snap.eligiblePrediction?.over === frame.over &&
              snap.eligiblePrediction?.innings === frame.innings)
          ) {
            refresh('demo');
            if (snap?.gameId !== frame.gameId || frame.innings === 2) refresh('ranks');
          } else if (frame.seq > snap.lastSeq) {
            cache.setQueryData(['demo'], { ...snap, lastSeq: frame.seq, score: frame.scoreAfter });
          }
        }
      };
      ws.onclose = () => {
        if (!done) timer = window.setTimeout(connect, 900 + Math.random() * 500);
      };
    }
    connect();
    return () => {
      done = true;
      clearTimeout(timer);
      socket?.close();
    };
  }, [cache]);
  async function act(action: () => Promise<void>) {
    setBusy(true);
    setNotice('');
    try {
      await action();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : 'Try again.');
      void snapshot.refetch();
    } finally {
      setBusy(false);
    }
  }
  if (!game) return <p>Loading match…</p>;
  return (
    <section className={styles.fans}>
      <div>
        <h2>
          {game.roster.find((p) => p.side === game.innings)?.team} · {game.score.runs}/
          {game.score.wickets} ({game.score.overs})
        </h2>
        {me ? (
          <button
            disabled={busy}
            onClick={() =>
              void act(async () => {
                await request('/api/auth/logout', me.token, {});
                setMe(undefined);
                cache.removeQueries({ queryKey: ['ranks'] });
              })
            }
          >
            Sign out · {me.user.name}
          </button>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const fields = Object.fromEntries(new FormData(e.currentTarget));
              void act(async () =>
                setMe(
                  await request<API['Identity']>(
                    '/api/auth/' + (signup ? 'signup' : 'login'),
                    '',
                    fields,
                  ),
                ),
              );
            }}
          >
            {signup && (
              <input
                name="name"
                aria-label="Display name"
                placeholder="Display name"
                required
                maxLength={60}
              />
            )}
            <input
              name="email"
              type="email"
              autoComplete="email"
              aria-label="Email"
              placeholder="Email"
              required
            />
            <input
              name="password"
              type="password"
              autoComplete={signup ? 'new-password' : 'current-password'}
              aria-label="Password"
              placeholder="Password (12+ characters)"
              minLength={12}
              maxLength={128}
              required
            />
            <button disabled={busy}>{signup ? 'Create account' : 'Sign in'}</button>
            <button type="button" onClick={() => setSignup(!signup)}>
              {signup ? 'Use existing account' : 'New fan?'}
            </button>
          </form>
        )}
        <h3>
          {target ? 'Innings ' + target.innings + ' · Pick over ' + target.over : 'Picks closed'}
        </h3>
        <p>
          10 points for the right range, 3 for an adjacent range, 0 otherwise. Extras count. Only
          full overs score.
        </p>
        {target && (
          <div>
            {['0-5', '6-10', '11+'].map((bucket) => (
              <button
                key={bucket}
                disabled={busy || !me || !!pick}
                onClick={() =>
                  void act(async () => {
                    await request(root + '/predictions', me?.token, {
                      ...target,
                      bucket,
                      gameId: game.gameId,
                    });
                    await board.refetch();
                  })
                }
              >
                {pick?.bucket === bucket ? '✓ ' : ''}
                {bucket}
              </button>
            ))}
          </div>
        )}
        <p role="alert">{notice}</p>
        <h3>
          Top fans{' '}
          {board.data?.viewer &&
            ' · You #' + board.data.viewer.rank + ' · ' + board.data.viewer.points + ' pts'}
        </h3>
        {board.data?.leaderboard.slice(0, 10).map((r) => (
          <p key={r.userId}>
            {r.rank}. {r.name} · {r.points} pts
          </p>
        ))}
        {board.data?.previous?.leaderboard
          .map((r) => (
            <p key={r.userId}>
              Previous game · #{r.rank} {r.name} · {r.points} pts
            </p>
          ))
          .slice(0, 3)}
      </div>
      <div>
        <h2>Fan chat</h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void act(async () => {
              await request(root + '/chat', me?.token, {
                text: draft,
                clientMessageId: draftId.current,
              });
              setDraft('');
              draftId.current = crypto.randomUUID();
            });
          }}
        >
          <input
            disabled={!me || busy}
            aria-label="Message"
            placeholder={me ? 'Cheer your side' : 'Sign in to chat'}
            value={draft}
            required
            maxLength={280}
            onChange={(e) => {
              setDraft(e.target.value);
              draftId.current = crypto.randomUUID();
            }}
          />
          <button disabled={!me || busy}>Send</button>
        </form>
        <div role="log">
          {messages
            .slice()
            .reverse()
            .map((m) => (
              <p key={m.id}>
                <strong>{m.name} </strong>
                <MessageText text={m.text} />
              </p>
            ))}
        </div>
      </div>
    </section>
  );
}
