import { expect, test, type Page } from '@playwright/test'
import { execFileSync } from 'node:child_process'

// Needs the API, a Celery worker and the frontend running, and FFmpeg on PATH.
// Set E2E_RTSP_URL to an authorized test stream to also verify the connection check.
const email = process.env.E2E_EMAIL!
const password = process.env.E2E_PASSWORD!
const stamp = Date.now()

async function signIn(page: Page) {
  await page.goto('/login')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Command Center' })).toBeVisible()
}

const open = (page: Page, name: string) => page.getByRole('link', { name, exact: true }).click()

test('upload, validate, integrity check, reject a bad file, delete', async ({ page }, info) => {
  const clip = info.outputPath('clip.mp4')
  execFileSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', 'testsrc=size=320x240:rate=10', '-t', '2',
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', clip])
  await signIn(page)

  await open(page, 'Videos')
  await page.getByRole('link', { name: 'Upload video' }).click()
  await page.getByLabel(/Video file/).setInputFiles(clip)
  await page.getByRole('button', { name: 'Upload' }).click()
  await expect(page.getByRole('heading', { name: 'clip.mp4' })).toBeVisible()
  await expect(page.getByText('320 × 240')).toBeVisible({ timeout: 20_000 })
  await expect(page.getByText('h264')).toBeVisible()

  await page.getByRole('button', { name: 'Run integrity check' }).click()
  await expect(page.getByText('20 frames decoded, no errors')).toBeVisible({ timeout: 20_000 })
  await expect(page.locator('main')).toHaveCSS('opacity', '1')
  await page.screenshot({ path: 'test-results/shots/video.png', fullPage: true })

  await page.getByRole('button', { name: 'Delete' }).click()
  await page.getByRole('button', { name: 'Delete video' }).click()
  await expect(page.getByRole('heading', { name: 'Uploaded Videos' })).toBeVisible()

  await page.getByRole('link', { name: 'Upload video' }).click()
  await page.getByLabel(/Video file/).setInputFiles({ name: 'fake.mp4', mimeType: 'video/mp4', buffer: Buffer.from('not a video') })
  await page.getByRole('button', { name: 'Upload' }).click()
  await expect(page.getByRole('alert')).toContainText('does not match')
})

test('register, check, edit, disable and delete a camera source', async ({ page }) => {
  const stream = process.env.E2E_RTSP_URL
  test.skip(!stream, 'E2E_RTSP_URL is not set')
  const name = `Camera ${stamp}`
  await signIn(page)
  await open(page, 'Video Sources')
  await page.getByRole('link', { name: 'Add source' }).click()
  await page.getByLabel('Camera name').fill(name)
  await page.getByLabel('Location').fill('Test bench')
  await page.getByLabel('Stream URL').fill(stream!)
  await page.getByLabel(/I am authorized/).check()
  await page.getByRole('button', { name: 'Add source' }).click()
  await expect(page.getByRole('heading', { name })).toBeVisible()

  await page.getByRole('button', { name: 'Check connection' }).click()
  await expect(page.getByText('online', { exact: true })).toBeVisible({ timeout: 25_000 })
  const secret = new URL(stream!).password
  expect(await page.content()).not.toContain(secret)
  await page.screenshot({ path: 'test-results/shots/source.png', fullPage: true })

  const wrong = new URL(stream!)
  wrong.password = 'wrong-password'
  await page.getByLabel(/New stream URL/).fill(wrong.toString())
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.getByText('unknown', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Check connection' }).click()
  await expect(page.getByText('unreachable', { exact: true })).toBeVisible({ timeout: 25_000 })

  await page.getByRole('button', { name: 'Disable', exact: true }).click()
  await page.getByRole('button', { name: 'Disable source' }).click()
  await expect(page.getByRole('button', { name: 'Enable', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Delete' }).click()
  await page.getByRole('button', { name: 'Delete source' }).click()
  await expect(page.getByRole('heading', { name: 'Camera Sources' })).toBeVisible()
  await expect(page.getByText(name)).toHaveCount(0)
})

test('change a role, disable an account and see both in the audit log', async ({ page }) => {
  await signIn(page)
  await open(page, 'Users')
  const invited = `staff-${stamp}@example.com`
  await page.getByRole('main').getByLabel('Email', { exact: true }).fill(invited)
  await page.getByRole('button', { name: 'Create invitation' }).click()
  const link = await page.getByLabel('Invitation link').inputValue()
  const token = new URL(link).hash.replace('#token=', '')
  const created = await page.request.post('/api/v1/auth/register', {
    data: { token, full_name: 'Sam Staff', password },
  })
  expect(created.status()).toBe(201)
  // That request replaced this context's refresh cookie, so sign in again.
  await page.context().clearCookies()
  await signIn(page)
  await open(page, 'Users')

  await page.getByLabel(`Role of ${invited}`).selectOption('supervisor')
  await page.getByRole('button', { name: 'Confirm' }).click()
  await expect(page.getByLabel(`Role of ${invited}`)).toHaveValue('supervisor')
  await page.getByRole('button', { name: `Disable ${invited}` }).click()
  await page.getByRole('button', { name: 'Confirm' }).click()
  await expect(page.getByRole('button', { name: `Enable ${invited}` })).toBeVisible()

  await open(page, 'Audit Logs')
  await expect(page.getByRole('cell', { name: 'users.disabled' }).first()).toBeVisible()
  await expect(page.getByRole('cell', { name: 'users.role_changed' }).first()).toBeVisible()
})

test('new pages fit a phone screen', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 740 })
  await signIn(page)
  for (const path of ['sources', 'sources/new', 'videos', 'videos/upload', 'jobs', 'users', 'audit-logs']) {
    await page.getByRole('button', { name: 'Open menu' }).waitFor()
    await page.evaluate((to) => {
      history.pushState({}, '', `/dashboard/${to}`)
      dispatchEvent(new PopStateEvent('popstate'))
    }, path)
    await expect(page.locator('main h1')).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), path).toBe(true)
  }
})
