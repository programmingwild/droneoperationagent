import { expect, test } from '@playwright/test'

test('a quick prompt returns a grounded answer', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: /Part 107 legality/i }).click()
  const answer = page.locator('.msg-assistant .answer').first()
  await expect(answer).toContainText(/part 107|waiver/i, { timeout: 120_000 })
  await expect(page.locator('.msg-tag').first()).toHaveText('GROUNDED')
})

test('an authorization opens the HITL modal and can be decided', async ({ page }) => {
  await page.goto('/')
  await page.locator('.composer textarea').fill('Can I fly the VX-6 for a battery inspection mission?')
  await page.locator('.send-btn').click()
  const modal = page.locator('.modal')
  await expect(modal).toBeVisible({ timeout: 120_000 })
  await modal.getByPlaceholder('Why this decision?').fill('e2e smoke: not authorized')
  await modal.getByRole('button', { name: 'Reject' }).click()
  await expect(modal).toBeHidden({ timeout: 120_000 })
})
