import { useEffect, useState } from 'react';
import { Moon, Sun, Radio, TableProperties, UsersRound, Sparkles, RotateCw, X } from 'lucide-react';
import { Connection } from './features/connection/Connection';
import { Fans, Modal, useFan } from './features/fans/Fans';
import { Ask } from './features/match/Ask';
import { Hero, Strip, Scorecard, Feed, Detail } from './features/match/Score';
import {
  connect,
  useLive,
  refresh,
  clearRecap,
  range,
  type Ball,
  type Snap,
} from './features/match/live';
import styles from './App.module.css';
import './styles/match.css';

import { restore } from './features/match/offline';
const pages = ['Live', 'Scorecard', 'Fans', 'Ask'];
const icons = [Radio, TableProperties, UsersRound, Sparkles];
function Theme({ light, toggle }: { light: boolean; toggle: () => void }) {
  return (
    <button
      className="theme"
      aria-label={light ? 'Use dark theme' : 'Use light theme'}
      onClick={toggle}
    >
      {light ? <Moon /> : <Sun />}
    </button>
  );
}
function Brand() {
  return (
    <div className={styles.brand}>
      <svg width="34" height="34" viewBox="0 0 36 36" aria-hidden="true">
        <rect width="36" height="36" rx="10" fill="var(--lime)" />
        <path d="M9 8h5v20H9zm6 10 8-10h6l-8 10 8 10h-6z" fill="var(--ink)" />
      </svg>
      Krikbuzz
    </div>
  );
}

export function App() {
  const [light, change] = useState(() =>
    localStorage.getItem('theme')
      ? localStorage.getItem('theme') === 'light'
      : (window.matchMedia?.('(prefers-color-scheme: light)').matches ?? false),
  );
  const snap = useLive((s) => s.snap);
  const [started, start] = useState(false);
  useEffect(() => {
    void restore()
      .then((saved) => {
        if (saved && !useLive.getState().snap) {
          useLive.setState({
            ...saved,
            rows: saved.snap.recentBalls,
            status: navigator.onLine ? 'Reconnecting' : 'Offline',
          });
          start(true);
        }
      })
      .catch(() => undefined);
  }, []);
  useEffect(() => {
    if (started) return connect();
  }, [started]);
  const theme = (
    <Theme
      light={light}
      toggle={() => {
        localStorage.setItem('theme', light ? 'dark' : 'light');
        change(!light);
      }}
    />
  );
  return (
    <div className={styles.shell} data-theme={light ? 'light' : 'dark'}>
      {snap ? (
        <Match s={snap} theme={theme} />
      ) : (
        <>
          <header>
            <div className={styles.bar}>
              <Brand />
              {theme}
            </div>
          </header>
          <main>
            <Connection start={() => start(true)} />
          </main>
        </>
      )}
    </div>
  );
}
export function Start({ start }: { start: () => void }) {
  useEffect(() => {
    start();
  }, [start]);

  const status = useLive((x) => x.status);
  return (
    <section className="panel skeleton">
      <h1>{status === 'Connecting' ? 'Loading scorecard…' : status}</h1>
      <button onClick={refresh}>Retry</button>
    </section>
  );
}
function Match({ s, theme }: { s: Snap; theme: React.ReactNode }) {
  const [page, go] = useState(() => (navigator.onLine ? 0 : 1));
  const [detail, inspect] = useState<Ball>();
  const [failure, fail] = useState(false);
  useEffect(() => {
    const seq = Number(new URLSearchParams(location.search).get('ball'));
    if (navigator.onLine && Number.isSafeInteger(seq) && seq > 0)
      void range(seq - 1, seq)
        .then((rows) => inspect(rows[0]))
        .catch(() => fail(true));
  }, []);
  const { status, recap, saved } = useLive();
  const fan = useFan(s);
  async function evidence(seq: number) {
    if (!fan.online) {
      const row = useLive.getState().rows.find((b) => b.seq === seq);
      if (row) inspect(row);
      else fail(true);
      return;
    }
    try {
      const [b] = await range(seq - 1, seq);
      if (!b) throw Error();
      inspect(b);
    } catch {
      fail(true);
    }
  }
  return (
    <>
      <header>
        <div className={styles.bar}>
          <Brand />
          <nav aria-label="Match sections">
            {pages.map((title, i) => {
              const Icon = icons[i]!;
              return (
                <button
                  key={title}
                  aria-current={page === i ? 'page' : undefined}
                  onClick={() => {
                    go(i);
                    window.scrollTo(0, 0);
                  }}
                >
                  <Icon />
                  {title}
                </button>
              );
            })}
          </nav>
          <div className="actions">
            {theme}
            {fan.account}
          </div>
        </div>
      </header>
      <main className="centre">
        <div className="matchline">
          <span className={fan.online ? 'live' : 'stale'}>{status}</span>
          <span>5 overs</span>
          <span>Match centre</span>
          {!fan.online && (
            <button onClick={refresh}>
              <RotateCw />
              Retry
            </button>
          )}
        </div>
        {fan.online && <h2 className="sr">Connected</h2>}
        {!fan.online && saved && (
          <p className="callout">
            Saved scorecard · {new Date(saved).toLocaleString()} · Updates paused
          </p>
        )}
        {fan.feedback}
        {recap.length > 0 && (
          <section className="callout">
            <div className="split">
              <b>While you were away</b>
              <button onClick={clearRecap} aria-label="Dismiss recap">
                <X />
              </button>
            </div>
            {recap.map((r, i) => (
              <p key={i}>
                {r.id} · {r.balls} deliveries · {r.runs} runs · {r.wickets} wickets{' '}
                {r.keys.map((n) => (
                  <button onClick={() => void evidence(n)} key={n}>
                    #{n}
                  </button>
                ))}
              </p>
            ))}
            <small>{fan.online ? 'Back live' : 'Catching up…'}</small>
          </section>
        )}
        <div hidden={page !== 0}>
          <div className="grid">
            <div className="left">
              <Hero s={s} />
            </div>
            <div className="right">
              <Strip s={s} />
              {fan.picks}
            </div>
          </div>
          <Feed s={s} />
        </div>
        <div hidden={page !== 1}>
          <Scorecard s={s} evidence={evidence} />
        </div>
        <div hidden={page !== 2}>
          <Fans fan={fan} />
        </div>
        <div hidden={page !== 3}>
          <Ask online={fan.online} evidence={evidence} />
        </div>
      </main>
      {fan.dialog}
      {detail && (
        <Modal title="Delivery evidence" close={() => inspect(undefined)}>
          <Detail s={s} b={detail} />
        </Modal>
      )}
      {failure && (
        <Modal title="Evidence unavailable" close={() => fail(false)}>
          Reconnect and retry.
        </Modal>
      )}
    </>
  );
}
