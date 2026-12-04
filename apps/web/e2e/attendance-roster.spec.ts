import { expect, test } from "@playwright/test"

const institution = "fc873e9b-1694-f3f5-a074-6176d1556782"
const group = "0685049a-a7d1-e99c-f29b-64e2be327637"
const session = "dff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const enrollment = "bff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const user = { id: "c5cf6abd-04a4-40dc-a639-cdcaf3910b1c", email: "teacher@example.test" }

test("shows an attendance table without overflowing the page", async ({ page }, info) => {
  await page.addInitScript(() => {
    localStorage.setItem("language", "es-CR")
    localStorage.setItem("theme", "light")
  })
  await page.route("**/api/v1/**", route => {
    const path = new URL(route.request().url()).pathname
    if (path.endsWith("/auth/session")) return route.fulfill({ json: { user } })
    if (path.endsWith("/profiles/me")) return route.fulfill({ json: user })
    if (path.endsWith("/me/context")) return route.fulfill({ json: { organizations: [], institutions: [] } })
    if (path.endsWith("/me/platform-capabilities")) return route.fulfill({ json: { can_verify_organizations: false } })
    if (path.endsWith("/me/institution-directory")) return route.fulfill({ json: { items: [], next_cursor: null } })
    if (path.endsWith("/academic/capabilities")) return route.fulfill({ json: { manage: false, my_groups: true } })
    if (path.endsWith("/sessions")) return route.fulfill({ json: [{
      id: session, group_id: group, occurs_on: "2026-11-29", label: "Español 7-A", created_at: "2026-11-29T12:00:00Z",
    }] })
    if (path.endsWith("/roster")) return route.fulfill({ json: [
      { enrollment_id: enrollment, record_id: enrollment, display_name: "Sofía Demo" },
      { enrollment_id: user.id, record_id: user.id, display_name: "Mateo Demo" },
    ] })
    return route.fulfill({ json: [] })
  })
  await page.goto("/institutions/" + institution + "/classrooms/" + group + "/attendance", { waitUntil: "domcontentloaded" })
  const table = page.getByRole("table", { name: "Lista de estudiantes" })
  const first = table.getByRole("row", { name: /Sofía Demo/ })
  await expect(first).toBeVisible()
  for (const [label, color] of [["Presente", "success"], ["Tardía", "warning"], ["Ausente", "destructive"]]) {
    const status = first.getByRole("button", { name: label })
    await status.click()
    await expect(status).toHaveAttribute("aria-pressed", "true")
    await expect(status).toHaveClass(new RegExp("\\btext-" + color + "\\b"))
  }
  await first.getByRole("textbox", { name: /motivo/i }).fill("Cita médica")
  await expect(first).toHaveAttribute("data-dirty", "")
  const register = page.getByRole("navigation", { name: "Paginación" }).getByRole("button", { name: "Registrar" })
  await expect(register).toBeEnabled()
  await expect(table.getByRole("columnheader", { name: "Acción" })).toHaveCount(0)
  await register.click()
  const confirmation = page.getByRole("alertdialog")
  await expect(confirmation).toBeVisible()
  await confirmation.getByRole("button", { name: "Cancelar" }).click()
  await expect(first).toHaveAttribute("data-dirty", "")
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.screenshot({ path: info.outputPath("attendance-roster.png"), fullPage: true })
  await page.getByRole("searchbox").fill("sofia")
  await expect(table.getByRole("row", { name: /Mateo Demo/ })).toHaveCount(0)
  await expect(first.getByRole("textbox", { name: /motivo/i })).toHaveValue("Cita médica")
})
