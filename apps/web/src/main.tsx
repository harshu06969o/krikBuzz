import { createRoot } from 'react-dom/client';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { isReady } from '../../../packages/contracts/src/status.ts';
import './style.css';

const client = new QueryClient();
async function check({ signal }: { signal: AbortSignal }) {
  const response = await fetch('/api/ready', {
    cache: 'no-store',
    signal: AbortSignal.any([signal, AbortSignal.timeout(4000)]),
  });
  if (!response.ok || !isReady(await response.json())) throw new Error('Connection failed');
  return true;
}

function Connection() {
  const { isError, isPending, isFetching, refetch, fetchStatus } = useQuery({
    queryKey: ['ready'],
    queryFn: check,
    retry: false,
    refetchInterval: 15000,
  });
  const failed = fetchStatus === 'paused' || isError;
  const state = failed ? 'offline' : isPending ? 'pending' : 'connected';
  return (
    <main>
      <header>
        <svg width="36" height="36" viewBox="0 0 36 36" aria-hidden="true">
          <rect width="36" height="36" rx="10" fill="var(--lime)" />
          <path d="M9 8h5v20H9zm6 10 8-10h6l-8 10 8 10h-6z" fill="var(--ink)" />
        </svg>
        Krikbuzz Live
      </header>
      <section data-state={state}>
        <svg className="ball" viewBox="0 0 80 80" aria-hidden="true">
          <circle cx="40" cy="40" r="39" fill="currentColor" />
          <g fill="none" stroke="var(--ivory)" strokeWidth="2.5" transform="rotate(32 40 40)">
            <path d="M40 1v78" />
            <path strokeDasharray="4 3" d="M34 2v76M46 2v76" />
          </g>
        </svg>
        <div role="status">
          <h1>{failed ? 'Connection lost' : isPending ? 'Connecting…' : 'Connected'}</h1>
          <p>
            {failed
              ? 'Check your connection and try again.'
              : isPending
                ? 'Checking the match service.'
                : 'The service is ready. Match updates aren’t available yet.'}
          </p>
        </div>
        {failed && (
          <button disabled={isFetching} onClick={() => void refetch()}>
            {isFetching ? 'Retrying…' : 'Try again'}
          </button>
        )}
      </section>
    </main>
  );
}
createRoot(document.getElementById('root')!).render(
  <QueryClientProvider client={client}>
    <Connection />
  </QueryClientProvider>,
);
