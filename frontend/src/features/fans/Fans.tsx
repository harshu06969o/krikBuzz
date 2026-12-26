import { Alerts } from './Alerts';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Trophy, Send, LockKeyhole, X, MessagesSquare, ChartNoAxesColumn } from 'lucide-react';
import {
  useLive,
  root,
  request,
  ApiFailure,
  refresh,
  addChat,
  type Types,
  type Snap,
  type Chat,
} from '../match/live';

type Rank = { rank: number; name: string; userId: string; points: number; correct: number };
type Pick = { gameId: string; innings: number; over: number; bucket: string };
type Board = {
  gameId: string;
  leaderboard: Rank[];
  viewer?: Rank | null;
  previous?: Board | null;
  picks?: (Pick & { points: number | null; cancelled: boolean })[];
};
type Identity = Types['Identity'];
export function MessageText({ text }: { text: string }) {
  return <span>{text}</span>;
}
export function Modal({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const node = ref.current!;
    const origin = document.activeElement;
    node.showModal();
    return () => {
      node.close();
      if (origin instanceof HTMLElement) origin.focus();
    };
  }, []);
  return (
    <dialog ref={ref} onCancel={close} aria-labelledby="dialog-title">
      <div className="split">
        <h2 id="dialog-title">{title}</h2>
        <button aria-label="Close" onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
export function useFan(s: Snap) {
  const [me, login] = useState<Identity>();
  const [modal, open] = useState('');
  const [signup, mode] = useState(false);
  const [busy, loading] = useState(false);
  const [err, error] = useState('');
  const [draft, edit] = useState('');
  const [cooldown, wait] = useState(0);
  const [pending, choose] = useState<Pick>();
  const mid = useRef(crypto.randomUUID());
  const version = useLive((x) => x.rankRefresh);
  const status = useLive((x) => x.status);
  const online = status === 'Live';
  const ranks = useQuery({
    queryKey: ['ranks', me?.user.id ?? 'public', s.gameId, version],
    enabled: online,
    gcTime: 0,
    queryFn: () => request<Board>(root + (me ? '/predictions' : '/leaderboard'), me?.token),
  });
  const board = ranks.data?.gameId === s.gameId ? ranks.data : undefined;
  useEffect(() => {
    if (!cooldown) return;
    const timer = setTimeout(() => wait(cooldown - 1), 1000);
    return () => clearTimeout(timer);
  }, [cooldown]);
  function close() {
    open('');
    error('');
    choose(undefined);
  }
  function auth() {
    error('');
    mode(false);
    open('auth');
  }
  function expired() {
    login(undefined);
    auth();
    error('Your session expired. Please sign in again.');
  }
  useEffect(() => {
    if (me && ranks.error instanceof ApiFailure && ranks.error.status === 401) {
      const timer = setTimeout(() => {
        login(undefined);
        mode(false);
        open('auth');
        error('Your session expired. Please sign in again.');
      }, 0);
      return () => clearTimeout(timer);
    }
  }, [ranks.error, me]);
  async function run(action: () => Promise<void>, fallback: string) {
    if (!online || busy) return;
    error('');
    loading(true);
    try {
      await action();
    } catch (e) {
      if (e instanceof ApiFailure) {
        if (e.status === 401 && me) {
          expired();
          return;
        }
        if (e.status === 409) {
          open('');
          choose(undefined);
          refresh();
          void ranks.refetch();
        }
        if (e.wait) wait(e.wait);
        error(e.status === 422 || e.status === 401 ? fallback : e.message);
      } else error('Connection interrupted. Try again.');
    } finally {
      loading(false);
    }
  }
  const t = s.eligiblePrediction;
  const locked = board?.picks?.find((p) => p.innings === t?.innings && p.over === t?.over);
  const changed =
    pending &&
    (pending.gameId !== s.gameId || pending.innings !== t?.innings || pending.over !== t?.over);
  const account = (
    <button
      className="account"
      disabled={!online || busy}
      onClick={() => (me ? open('account') : auth())}
    >
      {me ? me.user.name : 'Sign in'}
    </button>
  );
  const feedback = err ? <p role="alert">{err}</p> : null;
  const dialog =
    modal === 'auth' ? (
      <Modal title={signup ? 'Create account' : 'Sign in'} close={close}>
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault();
            const fields = Object.fromEntries(new FormData(e.currentTarget));
            void run(
              async () => {
                const result = await request<Identity>(
                  '/api/auth/' + (signup ? 'signup' : 'login'),
                  '',
                  fields,
                );
                login(result);
                open(pending ? 'confirm' : '');
              },
              signup ? 'Check your name, email and password.' : 'Email or password is incorrect.',
            );
          }}
        >
          {signup && (
            <label>
              Display name
              <input name="name" required autoComplete="nickname" maxLength={60} />
            </label>
          )}
          <label>
            Email
            <input name="email" type="email" required autoComplete="email" maxLength={254} />
          </label>
          <label>
            Password
            <input
              name="password"
              type="password"
              autoComplete={signup ? 'new-password' : 'current-password'}
              minLength={12}
              maxLength={128}
              required
            />
          </label>
          <small>Use 12–128 characters. Reloading signs you out.</small>
          {feedback}
          <button className="primary" disabled={busy || !online}>
            {busy ? 'One moment…' : signup ? 'Create account' : 'Sign in'}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              mode(!signup);
              error('');
            }}
          >
            {signup ? 'Already a member? Sign in' : 'New fan? Create account'}
          </button>
        </form>
      </Modal>
    ) : modal === 'confirm' && pending ? (
      <Modal title={changed ? 'Over changed' : 'Confirm prediction'} close={close}>
        <p>
          {changed
            ? 'The previous window closed. Check the new target before confirming.'
            : 'Once saved, your pick is locked.'}
        </p>
        {t && (
          <p>
            Innings {t.innings} · Over {t.over} · <b>{pending.bucket} runs</b>
          </p>
        )}
        {feedback}
        <button
          className="primary"
          disabled={!online || busy || !t || !!locked}
          onClick={() =>
            void run(async () => {
              if (!t || !me) return;
              await request(root + '/predictions', me.token, {
                ...t,
                bucket: pending.bucket,
                gameId: s.gameId,
              });
              close();
              await ranks.refetch();
            }, 'Invalid pick.')
          }
        >
          {locked
            ? 'Already locked'
            : !t
              ? 'Picks closed'
              : changed
                ? 'Confirm for new over'
                : 'Lock pick'}
        </button>
      </Modal>
    ) : modal === 'account' ? (
      <Modal title={me?.user.name ?? 'Account'} close={close}>
        {me && <Alerts token={me.token} />}
        {feedback}
        <button
          disabled={busy}
          onClick={() =>
            void run(async () => {
              await request('/api/auth/logout', me?.token, {});
              login(undefined);
              edit('');
              close();
            }, 'Logout failed')
          }
        >
          Sign out
        </button>
      </Modal>
    ) : null;
  const picks = (
    <section className="panel picks">
      <div className="split">
        <h2>
          <ChartNoAxesColumn /> Predict runs
        </h2>
        <small>+10 pts</small>
      </div>
      <p>{t ? 'Innings ' + t.innings + ' · Over ' + t.over : 'No more picks this game'}</p>
      {t && (
        <div className="options">
          {['0-5', '6-10', '11+'].map((bucket) => (
            <button
              key={bucket}
              aria-pressed={locked?.bucket === bucket}
              disabled={!online || !!locked || busy}
              onClick={() => {
                choose({ ...t, bucket, gameId: s.gameId });
                error('');
                if (me) open('confirm');
                else auth();
              }}
            >
              {locked?.bucket === bucket && <LockKeyhole />}
              {bucket}
            </button>
          ))}
        </div>
      )}
      <small>
        {locked ? 'Pick locked · Pending settlement' : '10 exact · 3 adjacent · 0 otherwise'}
      </small>
      {board?.picks
        ?.slice(-3)
        .reverse()
        .map((p) => (
          <p key={[p.innings, p.over].join()} className="pickRow">
            I{p.innings} · Over {p.over} · {p.bucket}{' '}
            <b>{p.cancelled ? 'Void' : p.points === null ? 'Pending' : p.points + ' pts'}</b>
          </p>
        ))}
    </section>
  );
  function send() {
    if (!me) {
      auth();
      return;
    }
    void run(async () => {
      const item = await request<Chat>(root + '/chat', me.token, {
        text: draft,
        clientMessageId: mid.current,
      });
      addChat([item]);
      edit('');
      mid.current = crypto.randomUUID();
    }, 'Could not publish. Keep your message friendly and within 280 characters.');
  }
  return {
    dialog,
    account,
    picks,
    board,
    me,
    online,
    draft,
    send,
    write: (v: string) => {
      edit(v);
      mid.current = crypto.randomUUID();
    },
    busy,
    cooldown,
    feedback: modal ? null : feedback,
    retry: () => void ranks.refetch(),
    rankError: ranks.isError,
  };
}

export function Fans({ fan }: { fan: ReturnType<typeof useFan> }) {
  const messages = useLive((s) => s.chat);
  const [past, previous] = useState(false);
  const [limit, show] = useState(25);
  const board = past ? fan.board?.previous : fan.board;
  const box = useRef<HTMLDivElement>(null);
  const pinned = useRef(true);
  const [more, notice] = useState(false);
  useEffect(() => {
    const t = requestAnimationFrame(() => {
      const node = box.current;
      if (!node) return;
      if (pinned.current) node.scrollTop = node.scrollHeight;
      else notice(true);
    });
    return () => cancelAnimationFrame(t);
  }, [messages]);
  return (
    <div className="grid">
      <section className="panel chat">
        <h2>
          <MessagesSquare /> Fan chat
        </h2>
        <div
          className="chatlog"
          tabIndex={0}
          aria-label="Messages"
          ref={box}
          onScroll={(e) => {
            const n = e.currentTarget;
            pinned.current = n.scrollHeight - n.scrollTop - n.clientHeight < 48;
            if (pinned.current) notice(false);
          }}
        >
          {limit < messages.length && (
            <button onClick={() => show(limit + 25)}>Older messages</button>
          )}
          {!messages.length && <p className="muted">No messages yet. Cheer your side.</p>}
          {messages.slice(-limit).map((m) => (
            <article key={m.id}>
              <b>{m.name}</b> <small>{new Date(m.createdAt).toLocaleTimeString()}</small>
              <p>
                <MessageText text={m.text} />
              </p>
            </article>
          ))}
        </div>
        {more && (
          <button
            onClick={() => {
              if (box.current) box.current.scrollTop = box.current.scrollHeight;
            }}
          >
            New messages ↓
          </button>
        )}
        <form
          className="compose"
          onSubmit={(e) => {
            e.preventDefault();
            fan.send();
          }}
        >
          <input
            placeholder="Cheer your side…"
            aria-label="Message"
            disabled={fan.busy}
            maxLength={280}
            value={fan.draft}
            onChange={(e) => fan.write(e.target.value)}
            required
          />
          <button
            className="primary"
            aria-label="Send message"
            disabled={!fan.online || fan.busy || !!fan.cooldown || !fan.draft.trim()}
          >
            {fan.cooldown ? fan.cooldown + 's' : fan.busy ? '…' : <Send />}
          </button>
        </form>
        <small>Moderated chat · Notifications muted</small>
      </section>
      <section className="panel">
        <h2>
          <Trophy /> Rankings
        </h2>
        <div className="filters">
          <button aria-pressed={!past} onClick={() => previous(false)}>
            Current
          </button>
          <button
            disabled={!fan.board?.previous}
            aria-pressed={past}
            onClick={() => previous(true)}
          >
            Previous
          </button>
        </div>
        {fan.rankError && <button onClick={fan.retry}>Retry rankings</button>}
        {board?.viewer && (
          <p className="callout">
            You · #{board.viewer.rank} · {board.viewer.points} pts
          </p>
        )}
        {!board?.leaderboard.length ? (
          <p className="muted">Ranks appear after the first settled pick.</p>
        ) : (
          board.leaderboard.map((r) => (
            <p className="pickRow" key={r.userId}>
              #{r.rank} {r.name}
              <b>{r.points} pts</b>
            </p>
          ))
        )}
        <details>
          <summary>Prediction rules</summary>
          <p>
            The first delivery closes the over. Extras count. A full over earns 10 points for the
            right range, 3 for a neighbouring range and 0 otherwise. Incomplete overs are void.
            Exact picks break ties, then user ID.
          </p>
        </details>
      </section>
    </div>
  );
}
