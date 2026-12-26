/* global document */
import { chromium } from 'playwright';
import process from 'node:process';
import { mkdir } from 'node:fs/promises';
const browser = await chromium.launch();
const dir = '../backend/docs/screens';
await mkdir(dir, { recursive: true });
try {
  const page = await browser.newPage({ colorScheme: 'dark' });
  await page.goto(process.env.BASE_URL ?? 'http://127.0.0.1:3000');
  await page.locator('.matchline .live').waitFor({ timeout: 50000 });
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: width === 1440 ? 940 : 844 });
    await page.screenshot({ path: dir + '/' + width + '.png' });
    if ((await page.evaluate(() => document.body.scrollWidth)) > width)
      process.stdout.write('overflow ' + width + '\n');
  }
  await page.getByRole('button', { name: 'Scorecard' }).click();
  await page.getByRole('button', { name: /theme/ }).click();
  await page.screenshot({ path: dir + '/card.png' });
  await page.setViewportSize({ width: 320, height: 844 });
  await page.evaluate(() => {
    document.documentElement.style.fontSize = '200%';
    for (const cell of document.querySelectorAll('tbody th'))
      cell.textContent = 'Longname'.repeat(6);
  });
  await page.screenshot({ path: dir + '/zoom.png' });
  process.stdout.write('zoom ' + (await page.evaluate(() => document.body.scrollWidth)) + '\n');
} finally {
  await browser.close();
}
