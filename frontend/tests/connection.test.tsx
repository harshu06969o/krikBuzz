import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { it, vi, expect } from 'vitest';
import { App } from '../src/App';

function mount() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
const ready = () =>
  Response.json({ status: 'ready', postgres: true, redis: true, simulatorAgeMs: null });

it('announces pending and connected state', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(ready()));
  mount();
  expect(screen.getByRole('status')).toHaveTextContent('Connecting');
  expect(await screen.findByText('Connected')).toBeVisible();
  expect(fetch).toHaveBeenCalledWith('/api/ready', expect.objectContaining({ cache: 'no-store' }));
});
it.each([Response.json({ status: 'ready' }), Response.json({}, { status: 503 })])(
  'rejects incomplete or failed readiness and retries',
  async (response) => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(response).mockResolvedValueOnce(ready()));
    mount();
    fireEvent.click(await screen.findByText('Try again'));
    expect(await screen.findByText('Connected')).toBeVisible();
  },
);
