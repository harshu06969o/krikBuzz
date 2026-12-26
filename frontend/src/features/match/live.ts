import { save } from './offline';
import { create } from 'zustand';
import type { components } from '../../services/api';
export type Types = components['schemas'];
export type Snap = Types['Snapshot'];
export type Ball = Types['Ball'];
export type Chat = Types['Message'];
export const root = '/api/matches/demo';

export class ApiFailure extends Error {
  constructor(
    public status: number,
    public wait: number,
    message: string,
  ) {
    super(message);
  }
}
export async function request<T>(path: string, token = '', body?: unknown): Promise<T> {
  const response = await fetch(path, {
    cache: 'no-store',
    signal: AbortSignal.timeout(8000),
    headers: {
      ...(token ? { Authorization: 'Bearer ' + token } : {}),
      ...(body ? { 'Content-Type': 'application/json' } : {}),
    },
    ...(body ? { method: 'POST', body: JSON.stringify(body) } : {}),
  });
  if (!response.ok)
    throw new ApiFailure(
      response.status,
      Number(response.headers.get('retry-after') ?? 0),
      (
        {
          401: 'Sign in again to continue.',
          409: 'Already picked or the over has changed.',
          422: 'Check your input.',
          429: 'Too many attempts. Please wait.',
          503: 'Service unavailable. Try again shortly.',
        } as Record<number, string>
      )[response.status] ?? 'Request failed.',
    );
  return response.status === 204 ? (undefined as T) : await response.json();
}
export async function range(start: number, end: number) {
  if (end <= start) return [];
  return (await request<Types['Balls']>(root + '/balls?since=' + start + '&through=' + end)).balls;
}
type Recap = { id: string; runs: number; wickets: number; balls: number; keys: number[] };
interface State {
  snap?: Snap;
  rows: Ball[];
  status: string;
  chat: Chat[];
  rankRefresh: number;
  recap: Recap[];
  saved?: number;
}
export const useLive = create<State>(() => ({
  rows: [],
  status: 'Connecting',
  chat: [],
  recap: [],
  rankRefresh: 0,
}));
export function merge<T>(old: T[], fresh: T[], key: (item: T) => number, limit = 160) {
  return [...new Map([...old, ...fresh].map((v) => [key(v), v])).values()]
    .sort((a, b) => key(a) - key(b))
    .slice(-limit);
}
export function addChat(messages: Chat[]) {
  useLive.setState((s) => ({ chat: merge(s.chat, messages, (m) => m.id) }));
}
export function clearRecap() {
  useLive.setState({ recap: [] });
}

export function connect() {
  const { getState: get, setState: set } = useLive;
  let ended = false,
    loading = false,
    queued = false,
    away = !!get().saved,
    recovering = false;
  let ws: WebSocket | undefined,
    retry = 0,
    lastChat = 0,
    lastFrame = Date.now();
  const pending = new Map<number, Ball>(),
    notes = new Map<number, string>();
  const versions = new Map<string, number>();
  let reconnects = 0;
  function note(b: Ball): Ball {
    const text = notes.get(b.seq);
    return text ? { ...b, commentary: text, commentaryStatus: 'ready' } : b;
  }
  async function chat() {
    let more = true;
    while (more && !ended) {
      const page = await request<{ messages: Chat[]; hasMore: boolean }>(
        root + '/chat?since=' + lastChat,
      );
      if (ended) return;
      addChat(page.messages);
      lastChat = page.messages.at(-1)?.id ?? lastChat;
      more = page.hasMore;
    }
  }
  function reconnect() {
    if (ended || retry) return;
    set({ status: navigator.onLine ? 'Reconnecting' : 'Offline' });
    away = true;
    retry = window.setTimeout(
      () => {
        retry = 0;
        void sync();
      },
      Math.min(8000, 500 * 2 ** Math.min(4, reconnects++)) + Math.random() * 400,
    );
  }
  function open(head: number) {
    if (ended || ws || !navigator.onLine) return;
    const url = new URL('/ws?matchId=demo&since=' + head, location.href);
    url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    const socket = (ws = new WebSocket(url));
    socket.onopen = () => {
      if (ended || socket !== ws) return;
      lastFrame = Date.now();
      reconnects = 0;
      recovering = true;
      set((s) => ({ rankRefresh: s.rankRefresh + 1 }));
      void chat().catch(() => socket.close());
      void sync();
    };
    socket.onmessage = ({ data }) => {
      if (ended || socket !== ws) return;
      const f = JSON.parse(data);
      if (f.type === 'ball') {
        lastFrame = Date.now();
        if (f.seq <= (get().snap?.lastSeq ?? 0)) return;
        if (pending.size < 160) pending.set(f.seq, f);
      } else if (f.type === 'chat') {
        addChat([f]);
        return;
      } else if (f.type === 'leaderboard') {
        if ((versions.get(f.gameId) ?? 0) < f.version) {
          versions.set(f.gameId, f.version);
          if (versions.size > 4) versions.delete(versions.keys().next().value!);
          set((s) => ({ rankRefresh: s.rankRefresh + 1 }));
        }
        return;
      } else if (f.type === 'commentary') {
        notes.set(f.ballSeq, f.commentary);
        if (notes.size > 200) notes.delete(notes.keys().next().value!);
        set((s) => ({ rows: s.rows.map(note) }));
        return;
      } else if (f.type !== 'summary') return;
      void sync();
    };
    socket.onclose = () => {
      if (socket === ws) {
        ws = undefined;
        reconnect();
      }
    };
  }
  async function sync() {
    if (ended) return;
    if (!navigator.onLine) {
      reconnect();
      return;
    }
    if (loading) {
      queued = true;
      return;
    }
    loading = true;
    try {
      const previous = get().snap;
      const snap = await request<Snap>(root);
      if (ended) return;
      let cursor = previous?.lastSeq ?? snap.lastSeq;
      if (cursor > snap.lastSeq) throw Error('Old snapshot');
      let rows = get().rows;
      const missed = new Map<string, Recap>();
      while (cursor < snap.lastSeq) {
        const live = pending.get(cursor + 1);
        const page = live ? [live] : await range(cursor, Math.min(cursor + 128, snap.lastSeq));
        if (ended) return;
        if (!page.length) throw Error('Missing ball');
        for (const ball of page) {
          if (ball.seq !== cursor + 1) throw Error('Sequence gap');
          cursor = ball.seq;
          pending.delete(cursor);
          if (away || document.hidden) {
            const id = ball.gameId.slice(0, 6) + ' · Innings ' + ball.innings;
            const item = missed.get(id) ?? { id, balls: 0, runs: 0, wickets: 0, keys: [] };
            item.balls++;
            item.runs += ball.runs;
            item.wickets += Number(ball.wicket);
            if (ball.wicket || ball.batRuns >= 4) item.keys.push(ball.seq);
            missed.set(id, item);
          }
        }
        rows = merge(rows, page, (b) => b.seq);
      }
      if (recovering && rows.length) {
        const first = rows[0]!.seq;
        rows = await range(first - 1, snap.lastSeq);
      }
      if (ended) return;
      rows = merge(rows, snap.recentBalls, (b) => b.seq).map(note);
      const online = ws?.readyState === WebSocket.OPEN;
      set((s) => ({
        snap,
        saved: Date.now(),
        rows,
        status: online ? 'Live' : 'Connecting',
        recap: missed.size ? [...s.recap, ...missed.values()].slice(-32) : s.recap,
        rankRefresh: s.rankRefresh + Number(previous?.gameId !== snap.gameId),
      }));
      if (online) {
        away = false;
        recovering = false;
      }
      void save(snap).catch(() => undefined);
      open(cursor);
    } catch {
      if (!ended) {
        ws?.close();
        reconnect();
      }
    } finally {
      loading = false;
      if (queued) {
        queued = false;
        void sync();
      }
    }
  }
  function resume() {
    if (document.hidden) return;
    clearTimeout(retry);
    retry = 0;
    recovering = true;
    if (ws?.readyState === WebSocket.OPEN) {
      void chat().catch(() => ws?.close());
      set((s) => ({ rankRefresh: s.rankRefresh + 1 }));
    }
    void sync();
  }
  function lost() {
    ws?.close();
    reconnect();
  }
  const stale = setInterval(() => {
    if (ws && Date.now() - lastFrame > 9500) {
      set({ status: 'Stale' });
      ws.close();
    }
  }, 2500);
  window.addEventListener('online', resume);
  window.addEventListener('offline', lost);
  window.addEventListener('krik-refresh', resume);
  document.addEventListener('visibilitychange', resume);
  void sync();
  return () => {
    ended = true;
    ws?.close();
    clearInterval(stale);
    clearTimeout(retry);
    window.removeEventListener('online', resume);
    window.removeEventListener('offline', lost);
    window.removeEventListener('krik-refresh', resume);
    document.removeEventListener('visibilitychange', resume);
  };
}
export function refresh() {
  window.dispatchEvent(new Event('krik-refresh'));
}
