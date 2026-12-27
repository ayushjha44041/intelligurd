import { expect, test, type Page } from '@playwright/test'

const email = process.env.E2E_EMAIL!
const password = process.env.E2E_PASSWORD!

async function signIn(page: Page, who: string) {
  await page.getByLabel('Email').fill(who)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
}

function watchErrors(page: Page) {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => m.text().includes('Content Security Policy') && errors.push(m.text()))
  return errors
}

test('landing page renders the 3D hero', async ({ page }) => {
  const errors = watchErrors(page)
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Intelligence Beyond Surveillance.')
  await expect(page.locator('canvas')).toBeVisible()
  await page.screenshot({ path: 'test-results/shots/landing.png' })
  expect(errors).toEqual([])
})

test('reduced motion gets the static fallback', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/')
  await expect(page.getByTestId('globe-fallback')).toBeVisible()
  await expect(page.locator('canvas')).toHaveCount(0)
})

test('sign in, invite, register, role limits and sign out', async ({ page, browser }) => {
  const errors = watchErrors(page)
  await page.goto('/dashboard/users')
  await expect(page).toHaveURL(/\/login$/)
  await signIn(page, email)
  await expect(page).toHaveURL(/\/dashboard\/users$/)

  const invited = `operator-${Date.now()}@example.com`
  await page.getByRole('main').getByLabel('Email').fill(invited)
  await page.getByRole('button', { name: 'Create invitation' }).click()
  const link = await page.getByLabel('Invitation link').inputValue()

  const other = await (await browser.newContext()).newPage()
  await other.goto(link)
  await other.getByLabel('Full name').fill('Olive Operator')
  await other.getByLabel(/Password/).fill(password)
  await other.getByRole('button', { name: 'Create account' }).click()
  await expect(other.getByRole('heading', { name: 'Command Center' })).toBeVisible()
  await expect(other.getByRole('link', { name: 'Users' })).toHaveCount(0)
  await other.goto('/dashboard/users')
  await expect(other.getByRole('alert')).toContainText('permission')

  await page.reload()
  await expect(page.getByRole('cell', { name: invited, exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Command Center' }).click()
  await expect(page.getByText('API and database: Connected')).toBeVisible()
  await expect(page.locator('main')).toHaveCSS('opacity', '1')
  await page.screenshot({ path: 'test-results/shots/dashboard.png' })
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL(/\/login$/)
  expect(errors).toEqual([])
})

test('mobile dashboard uses a drawer without sideways scrolling', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 740 })
  await page.goto('/')
  const fits = () => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)
  expect(await fits()).toBe(true)
  await page.goto('/login')
  await signIn(page, email)
  await page.getByRole('button', { name: 'Open menu' }).click()
  await page.getByRole('link', { name: 'Settings' }).click()
  await page.getByLabel('Theme').selectOption('light')
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')
  expect(await fits()).toBe(true)
  await expect(page.locator('main')).toHaveCSS('opacity', '1')
  await page.screenshot({ path: 'test-results/shots/mobile.png' })
})
