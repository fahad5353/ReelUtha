import { test, expect, _electron as electron } from '@playwright/test';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

test('Phase 2 & 3: Golden Branch UI, anchored menu, and SQLite profile persistence', async () => {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'reelutha-e2e-'));
  const dbPath = path.join(tmpDir, 'test.db');

  // 1. Verify fresh production launch is empty (no sample profiles)
  let app = await electron.launch({
    args: [path.resolve('dist-electron/main.js')],
    env: { ...process.env, REELUTHA_DB: dbPath },
  });
  let page = await app.firstWindow();
  await page.setViewportSize({ width: 1366, height: 768 });

  await expect(page.getByText('No profiles saved yet')).toBeVisible();
  await expect(page.getByLabel('Download quality')).toHaveValue('best');
  await expect(page.getByRole('button', { name: /Output folder/i })).toContainText('Choose folder');
  await expect(page.getByRole('button', { name: 'Download Latest Videos' })).toBeDisabled();

  // 2. Add main profile with bare YouTube URL -> Choose a tab -> Videos
  await page.getByPlaceholder('Paste main profile link').fill('https://youtube.com/@Google');
  await page.getByRole('button', { name: '+ Add profile' }).click();
  await expect(page.getByText('Choose a tab for @Google:')).toBeVisible();
  await page.getByRole('button', { name: 'Videos', exact: true }).click();
  await expect(page.getByText('@Google').first()).toBeVisible();
  await expect(page.getByText('No Groups').first()).toBeVisible();
  await expect(page.getByText('1 of 1 selected')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Open @Google in browser' })).toHaveAttribute('title', 'Open in browser');

  // 3. Add 4 sub-profiles to verify no fixed limit + golden branch order
  for (const subUrl of [
    'https://instagram.com/subone/reels',
    'https://tiktok.com/@subtwo',
    'https://youtube.com/@subthree/shorts',
    'https://instagram.com/subfour',
  ]) {
    await page.getByRole('button', { name: '+ Add sub-profile' }).click();
    await page.getByPlaceholder('https://instagram.com/username/reels').fill(subUrl);
    await page.getByRole('button', { name: 'Save sub-profile' }).click();
  }
  await expect(page.getByText('4 subs')).toBeVisible();

  // 4. Test anchored ⋯ menu on sub-profile: Edit nickname & Move up, plus Escape focus return
  const manageSubTwo = page.getByRole('button', { name: 'Manage @subtwo' });
  await manageSubTwo.click();
  const pop = page.locator('.pop');
  await expect(pop).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(pop).toBeHidden();
  await expect(manageSubTwo).toBeFocused();

  // Reopen and move @subtwo up to position 1
  await manageSubTwo.click();
  await page.getByRole('button', { name: 'Move up' }).click();
  await expect(pop).toBeHidden();

  // Edit nickname on main profile
  await page.getByRole('button', { name: 'Manage @Google' }).click();
  await page.getByRole('button', { name: 'Edit nickname' }).click();
  await page.getByPlaceholder('Use social username').fill('Google Official');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByText('Google Official')).toBeVisible();

  await app.close();

  // 5. Restart app and verify SQLite persistence (nickname + 4 subs + order)
  app = await electron.launch({
    args: [path.resolve('dist-electron/main.js')],
    env: { ...process.env, REELUTHA_DB: dbPath },
  });
  page = await app.firstWindow();
  await expect(page.getByText('Google Official')).toBeVisible();
  await expect(page.getByText('4 subs')).toBeVisible();

  // Expand and verify @subtwo is still at rank 1
  await page.getByRole('button', { name: /4 subs/ }).click();
  const firstSub = page.locator('.children .account').first();
  await expect(firstSub).toContainText('@subtwo');

  // Test Cancel delete and Delete entire profile
  await page.getByRole('button', { name: 'Manage Google Official' }).click();
  await page.getByRole('button', { name: 'Delete entire profile' }).click();
  await expect(page.getByText('Delete entire profile?')).toBeVisible();
  await page.getByRole('button', { name: 'Cancel' }).click();
  await expect(page.getByText('Google Official')).toBeVisible();

  await page.getByRole('button', { name: 'Manage Google Official' }).click();
  await page.getByRole('button', { name: 'Delete entire profile' }).click();
  await page.getByRole('button', { name: 'Delete', exact: true }).click();
  await expect(page.getByText('No profiles saved yet')).toBeVisible();

  // 6. Verify Groups tab (create named group, Back button, double-click drill-down) and Single Video tab
  await page.getByRole('tab', { name: 'Groups' }).click();
  await expect(page.getByText('No groups created yet')).toBeVisible();
  await page.getByPlaceholder('Enter group name (e.g. Daily Reels)').fill('Daily Reels');
  await page.getByRole('button', { name: '+ Create group' }).click();
  await expect(page.getByRole('button', { name: 'Back' })).toBeVisible();
  await page.getByRole('button', { name: 'Back' }).click();
  await expect(page.getByText('Daily Reels', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Download Group Videos' })).toBeEnabled();
  await page.getByText('Daily Reels', { exact: true }).dblclick();
  await expect(page.getByRole('button', { name: 'Back' })).toBeVisible();

  await page.getByRole('tab', { name: 'Single Video' }).click();
  await expect(page.getByText('Single video download')).toBeVisible();
  await expect(page.getByRole('button', { name: /Single video folder/i })).toContainText('Choose folder');
  await expect(page.getByPlaceholder('Paste video or reel link')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Check quality' })).toBeVisible();

  await app.close();
  fs.rmSync(tmpDir, { recursive: true, force: true });
});
