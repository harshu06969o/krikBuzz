import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

test('gateway preserves API and socket paths', async ({ page, request }) => {
  const health = await request.get('/api/health');
  expect(health.status()).toBe(200);
  expect(await health.text()).toBe('{"status":"ok"}');
  for (const path of ['/api', '/ws', '/api/missing', '/ws/missing']) {
    const response = await request.get(path);
    expect(response.status()).toBe(404);
    expect((await response.json()).error.code).toBe('NOT_FOUND');
  }
  await page.goto('/match/centre');
  await expect(page.getByRole('heading', { name: 'Connected' })).toBeVisible();
  const probe = await page.evaluate(
    () =>
      new Promise((resolve, reject) => {
        const url = new URL('/ws/health', location.href);
        url.protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
        const socket = new WebSocket(url);
        let frame: string;
        socket.onmessage = (e) => {
          frame = e.data;
        };
        socket.onerror = () => reject(Error('WebSocket failed'));
        socket.onclose = (e) => resolve([frame, e.code]);
      }),
  );
  expect(probe).toEqual(['{"status":"ok"}', 1000]);
});

for (const width of [320, 390, 768, 1440]) {
  test('responsive shell ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await page.goto('/');
    await expect(page.getByText('Connected', { exact: true })).toBeVisible();
    for (const theme of ['light', 'dark']) {
      expect(await page.evaluate(() => document.body.scrollWidth)).toBeLessThanOrEqual(width);
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
      await page.screenshot({ path: 'test-results/' + width + '-' + theme + '.png' });
      await page.getByRole('button', { name: /theme/ }).click();
    }
  });
}
