import { expect, test, type Page } from '@playwright/test';
import path from 'path';

const photo = path.join(__dirname, '../../backend/tests/fixtures/portrait.jpg'), shots = process.env.SHOTS;
const shot = async (page: Page, name: string, full = true) => {
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), `sideways scroll on ${name}`).toBeLessThanOrEqual(0);
  if (shots) await page.screenshot({ path: `${shots}/${test.info().project.name}-${name}.png`, fullPage: full });
};

test.beforeEach(({ page }) => {
  const problems: string[] = [];
  page.on('pageerror', e => problems.push(e.message));
  test.info().annotations.push({ type: 'problems', description: '' });
  (page as Page & { problems?: string[] }).problems = problems;
});
test.afterEach(async ({ page }) => {
  expect((page as Page & { problems?: string[] }).problems).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), 'sideways scroll').toBeLessThanOrEqual(0);
});

async function toResults(page: Page) {
  await page.goto('/');
  await page.locator('input[type=file]').setInputFiles(photo);
  await expect(page.getByRole('heading', { name: 'Check your photo' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Continue' })).toBeDisabled();
  await page.getByRole('checkbox').check();
  await page.getByRole('button', { name: 'Continue' }).click();
  await expect(page.getByRole('heading', { name: 'Confirm your hair' })).toBeVisible({ timeout: 20_000 });
}
async function toRecs(page: Page) {
  await toResults(page);
  await page.getByLabel('Natural texture').selectOption('coily');
  await page.getByLabel('Length on top').selectOption('short');
  await page.getByRole('button', { name: 'See my haircuts' }).click();
  await expect(page.locator('main ol > li')).toHaveCount(5);
}

test('full journey: upload, analyse, rank, try on, compare, save, card, delete', async ({ page }) => {
  await page.goto('/'); await shot(page, '01-home');
  await toResults(page); await shot(page, '02-results');
  await expect(page.locator('svg polygon')).toBeVisible();
  await page.getByLabel('Natural texture').selectOption('coily');
  await page.getByLabel('Length on top').selectOption('short');
  await page.getByRole('button', { name: 'See my haircuts' }).click();
  await expect(page.locator('main ol > li')).toHaveCount(5); await shot(page, '03-recs');
  const names = await page.locator('main ol h2').allTextContents();
  await page.getByRole('button', { name: 'Low maintenance' }).click();
  await expect(page.getByText(/Matches your preference/).first()).toBeVisible();
  expect(names[0]).toMatch(/^1\. /);

  await page.getByRole('link', { name: 'Try it on my photo' }).first().click();
  await page.getByRole('button', { name: 'Generate preview' }).click();
  await expect(page.getByRole('heading', { name: 'Send your photo?' })).toBeVisible();
  await page.getByRole('button', { name: 'Agree and generate' }).click();
  await expect(page.getByText(/Cutting your hair|Waiting to start|Preparing|Checking/)).toBeVisible();
  const slider = page.getByRole('slider', { name: /Compare Before/ });
  await expect(slider).toBeVisible({ timeout: 25_000 }); await shot(page, '04-tryon');
  await slider.focus(); await page.keyboard.press('ArrowRight'); await expect(slider).toHaveValue('51');
  await page.getByRole('button', { name: 'Side by side' }).click();
  await expect(page.getByAltText('Your photo')).toBeVisible();
  const [dl] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: 'Download' }).click()]);
  expect(dl.suggestedFilename()).toMatch(/^hairfit-.*\.jpg$/);

  await page.getByRole('button', { name: 'Show my barber' }).click();
  await expect(page.getByAltText(/^Barber card/)).toBeVisible(); await shot(page, '05-card', false);
  const [card] = await Promise.all([page.waitForEvent('download'), page.getByRole('dialog').getByRole('button', { name: 'Download' }).click()]);
  expect(card.suggestedFilename()).toMatch(/barber-card\.png$/);
  await page.getByRole('button', { name: 'Close' }).click();

  // saving needs an account; the guest's photo and preview come along
  await page.getByRole('button', { name: /^Save / }).click();
  await page.getByRole('link', { name: 'Sign in or create an account' }).click();
  await page.getByRole('button', { name: 'Create an account' }).click();
  const email = `e2e-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@example.com`;
  await page.getByLabel('Email').fill(email); await page.getByLabel(/^Password/).fill('long-enough');
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page.getByText('Signed in as')).toBeVisible(); await shot(page, '06-settings');
  await page.getByRole('link', { name: 'Try-on' }).filter({ visible: true }).click();
  await expect(slider).toBeVisible();
  await page.getByRole('button', { name: /^Save / }).click();
  await expect(page.getByRole('button', { name: /^Remove / })).toBeVisible();

  // favourites survive signing out and back in
  await page.goto('/settings'); await page.getByRole('button', { name: 'Sign out' }).click();
  await page.getByLabel('Email').fill(email); await page.getByLabel(/^Password/).fill('long-enough');
  await page.getByRole('main').getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByText('Signed in as')).toBeVisible();
  await page.goto('/saved'); await expect(page.getByAltText(/^Your preview of/)).toBeVisible(); await shot(page, '07-saved');
  await page.getByRole('button', { name: 'Remove' }).click(); await expect(page.getByText('Nothing saved yet')).toBeVisible();

  await page.goto('/settings'); await page.getByRole('button', { name: 'Delete account' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Delete account' }).click();
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
  await page.goto('/recommendations'); await expect(page.getByText('No haircuts yet')).toBeVisible();
});

test('camera, retake and crop', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Take a photo' }).click();
  await expect(page.getByRole('button', { name: 'Take photo', exact: true })).toBeEnabled({ timeout: 15_000 }); await shot(page, '08-camera');
  await page.getByRole('button', { name: 'Take photo', exact: true }).click();
  await page.getByRole('button', { name: 'Retake' }).click();
  await page.getByRole('button', { name: 'Take photo', exact: true }).click();
  await page.getByRole('button', { name: 'Crop' }).click();
  await page.getByLabel('Zoom').fill('1.1'); await shot(page, '09-crop');
  await page.getByRole('button', { name: 'Use this crop' }).click();
  await page.getByRole('checkbox').check(); await page.getByRole('button', { name: 'Continue' }).click();
  await expect(page.getByRole('heading', { name: 'Confirm your hair' })).toBeVisible({ timeout: 20_000 });
  await page.getByRole('button', { name: 'Replace photo' }).click();
  await expect(page.getByRole('button', { name: 'Upload photo' })).toBeVisible();
});

test('camera refused shows a way forward', async ({ page }) => {
  await page.addInitScript(() => { navigator.mediaDevices.getUserMedia = async () => { throw new DOMException('no', 'NotAllowedError'); }; });
  await page.goto('/analysis?start=camera');
  await expect(page.getByText(/Camera access is off/)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Upload photo' })).toBeVisible();
});

test('bad photos and failures are explained', async ({ page }) => {
  await page.goto('/analysis');
  await page.locator('input[type=file]').setInputFiles({ name: 'x.jpg', mimeType: 'image/jpeg', buffer: Buffer.from('nope') });
  await expect(page.getByText(/couldn’t open that file/)).toBeVisible();
  await page.locator('input[type=file]').setInputFiles(path.join(__dirname, '../../backend/tests/fixtures/no-face.png'));
  await page.getByRole('checkbox').check(); await page.getByRole('button', { name: 'Continue' }).click();
  await expect(page.getByText(/couldn't find a face/)).toBeVisible({ timeout: 20_000 });
  await toRecs(page);
  await page.goto('/try-on?style=high-fade');
  await page.getByRole('button', { name: 'Generate preview' }).click(); await page.getByRole('button', { name: 'Agree and generate' }).click();
  await expect(page.getByText(/image service had a problem/)).toBeVisible({ timeout: 30_000 });
  await page.route('**/api/sessions/**', r => r.abort());
  await page.getByRole('button', { name: 'Generate again' }).click();
  await expect(page.getByText(/can’t reach HAIRFIT/)).toBeVisible();
});

test('catalogue search, filters and every style page', async ({ page }) => {
  await page.goto('/styles');
  await expect(page.getByText('34 styles')).toBeVisible(); await shot(page, '10-styles');
  await page.getByLabel('Hair texture').selectOption('coily'); await page.getByRole('button', { name: 'African and natural' }).click();
  await expect(page.getByText('11 styles')).toBeVisible();
  await page.getByRole('searchbox').fill('zzz'); await page.getByRole('button', { name: 'Clear filters' }).click();
  await expect(page.getByText('34 styles')).toBeVisible();
  await page.getByRole('link', { name: /360 Waves/ }).click();
  await expect(page.getByRole('heading', { name: '360 Waves' })).toBeVisible(); await expect(page.getByText('Ask your barber for')).toBeVisible(); await shot(page, '11-style');
  await page.goto('/styles/nope'); await expect(page.getByText('Style not found')).toBeVisible();
  await page.goto('/privacy'); await expect(page.getByRole('heading', { name: 'Training' })).toBeVisible();
});
