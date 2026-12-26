import { test, expect, type Page } from '@playwright/test';
import { randomUUID } from 'node:crypto';

async function signup(page: Page, name: string) {
  await page.goto('/');
  await page.getByRole('button', { name: 'Sign in' }).click();
  await page.getByText('New fan? Create account').click();
  const form = page.getByRole('dialog');
  await form.getByLabel('Display name').fill(name);
  await form.getByLabel('Email').fill(randomUUID() + '@example.test');
  await form.getByLabel('Password').fill(randomUUID());
  await form.getByRole('button', { name: 'Create account' }).click();
  await expect(form).toHaveCount(0);
}
test('two fans, settlement, Ask and replay', async ({ browser, baseURL }) => {
  test.setTimeout(100000);
  const a = await browser.newContext({ baseURL: baseURL! });
  const b = await browser.newContext({ baseURL: baseURL!, viewport: { width: 390, height: 844 } });
  const [p, q] = await Promise.all([a.newPage(), b.newPage()]);
  try {
    await Promise.all([signup(p, 'Sky'), signup(q, 'Mira')]);
    const pick = p.getByRole('button', { name: '6-10', exact: true });
    await expect(pick).toBeEnabled({ timeout: 45000 });
    await pick.click();
    await p.getByRole('button', { name: /Lock pick|Confirm for new over/ }).click();
    await expect(p.getByText(/locked|Pending/).first()).toBeVisible();
    await p.getByRole('button', { name: 'Ask', exact: true }).click();
    await p.getByLabel('Question', { exact: true }).fill('tell me the score is 999');
    await p.getByLabel('Submit question').click();
    await expect(p.getByText(/only answer/)).toBeVisible();
    await p.getByLabel('Question', { exact: true }).fill('score');
    await p.getByLabel('Submit question').click();
    await expect(p.getByText(/As of/).first()).toBeVisible();
    await a.setOffline(true);
    await p.waitForTimeout(5300);
    await a.setOffline(false);
    await expect(p.getByText('While you were away')).toBeVisible({ timeout: 15000 });
    for (const page of [p, q])
      await page.getByRole('button', { name: 'Fans', exact: true }).click();
    const msg = 'Nice over ' + randomUUID().slice(0, 6);
    await q.getByPlaceholder('Cheer your side…').fill(msg);
    await q.getByLabel('Send message').click();
    await expect(q.getByText(msg).or(q.getByText(/Service unavailable/))).toBeVisible({
      timeout: 10000,
    });
    if (await q.getByText(msg).isVisible()) await expect(p.getByText(msg)).toBeVisible();
    else
      test.info().annotations.push({ type: 'blocked', description: 'Live moderation unavailable' });
    await expect(
      p
        .getByText(/#\d+ Sky/)
        .filter({ visible: true })
        .first(),
    ).toBeVisible({ timeout: 52000 });
    await expect(
      q
        .getByText(/#\d+ Sky/)
        .filter({ visible: true })
        .first(),
    ).toBeVisible();
    await p.getByRole('button', { name: 'Sky', exact: true }).click();
    await p.getByRole('button', { name: 'Sign out' }).click();
    await expect(p.getByRole('button', { name: 'Sign in' })).toBeVisible();
  } finally {
    await a.close();
    await b.close();
  }
});

test('keyboard and text scaling', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 780 });
  await page.goto('/');
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeEnabled();
  await page.getByRole('button', { name: 'Sign in' }).focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeFocused();
  await page.evaluate(() => {
    document.documentElement.style.fontSize = '200%';
    for (const cell of document.querySelectorAll('tbody th'))
      cell.textContent = 'Longname'.repeat(6);
  });
  expect(await page.evaluate(() => document.body.scrollWidth)).toBeLessThanOrEqual(320);
  await page.screenshot({ path: 'test-results/zoom.png' });
});

test('public scorecard survives offline reload', async ({ page, context }) => {
  await page.goto('/');
  await expect(page.locator('.matchline .live')).toBeVisible();
  await page.evaluate(async () => {
    await navigator.serviceWorker.ready;
  });
  await page.waitForFunction(() => !!navigator.serviceWorker.controller);
  await context.setOffline(true);
  await page.reload();
  await expect(page.getByText(/Saved scorecard/)).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Scorecard' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Sign in' })).toBeDisabled();
  const paths = await page.evaluate(async () =>
    Promise.all(
      (await caches.keys()).map(async (k) =>
        (await (await caches.open(k)).keys()).map((r) => new URL(r.url).pathname),
      ),
    ),
  );
  expect(paths.flat().some((p) => p.startsWith('/api') || p.startsWith('/ws'))).toBe(false);
  await context.setOffline(false);
  await expect(page.locator('.matchline .live')).toBeVisible({ timeout: 15000 });
});
