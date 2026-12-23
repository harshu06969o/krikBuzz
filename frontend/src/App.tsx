import { Routes, Route } from 'react-router-dom';
import { Moon, Sun } from 'lucide-react';
import { useState } from 'react';
import { Connection } from './features/connection/Connection';
import styles from './App.module.css';

export function App() {
  const [light, setLight] = useState(
    () => window.matchMedia?.('(prefers-color-scheme: light)').matches ?? false,
  );
  return (
    <div className={styles.shell} data-theme={light ? 'light' : 'dark'}>
      <header>
        <div className={styles.bar}>
          <div className={styles.brand}>
            <svg width="36" height="36" viewBox="0 0 36 36" aria-hidden="true">
              <rect width="36" height="36" rx="10" fill="var(--lime)" />
              <path d="M9 8h5v20H9zm6 10 8-10h6l-8 10 8 10h-6z" fill="var(--ink)" />
            </svg>
            Krikbuzz <span>Live</span>
          </div>
          <button
            aria-label={light ? 'Use dark theme' : 'Use light theme'}
            onClick={() => setLight(!light)}
          >
            {light ? <Moon /> : <Sun />}
          </button>
        </div>
      </header>
      <main>
        <Routes>
          <Route path="*" element={<Connection />} />
        </Routes>
      </main>
    </div>
  );
}
