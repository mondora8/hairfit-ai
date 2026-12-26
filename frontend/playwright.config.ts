import { defineConfig, devices } from '@playwright/test';
import fs from 'fs';

const photo = `${__dirname}/../backend/tests/fixtures/portrait.jpg`, camera = `${__dirname}/e2e/.camera.mjpeg`;
if (!fs.existsSync(photo)) throw new Error('Add backend/tests/fixtures/portrait.jpg first. See README, "Tests".');
if (!fs.existsSync(camera)) throw new Error('Start the fake model server first: it also writes the webcam feed. See README, "Tests".');

// Needs the backend on :8000 (with the fake image model) and `npm start` on :3000. See README, "Tests".
export default defineConfig({
  testDir: 'e2e', workers: 2, timeout: 60_000, reporter: 'line',
  use: {
    baseURL: process.env.E2E_URL ?? 'http://localhost:3000', permissions: ['camera'],
    launchOptions: { args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', `--use-file-for-fake-video-capture=${camera}`] },
  },
  projects: [{ name: 'phone', use: { ...devices['Pixel 7'] } }, { name: 'desktop', use: { viewport: { width: 1280, height: 860 } } }],
});
