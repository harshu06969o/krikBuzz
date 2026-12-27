import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter } from 'react-router-dom';
import { App } from './App';
import { Boundary } from './components/ui/Boundary';
import { api } from './services/endpoints';
import './styles/base.css';

if (api.configured && import.meta.env.PROD && 'serviceWorker' in navigator) {
  void navigator.serviceWorker.register('/sw.js').catch(() => undefined);
}
const client = new QueryClient({
  defaultOptions: { queries: { retry: false, refetchOnWindowFocus: true } },
});
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Boundary>
      <QueryClientProvider client={client}>
        <BrowserRouter>
          {api.configured ? (
            <App />
          ) : (
            <main role="alert">
              <h1>Krikbuzz Live</h1>
              <p>Invalid VITE_API_BASE. Set the HTTPS backend URL and redeploy the frontend.</p>
            </main>
          )}
        </BrowserRouter>
      </QueryClientProvider>
    </Boundary>
  </StrictMode>,
);
