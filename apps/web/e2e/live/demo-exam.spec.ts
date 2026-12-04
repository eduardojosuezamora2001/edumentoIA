import { expect, test } from "@playwright/test"

const password = process.env.DEMO_E2E_PASSWORD
test.skip(!password, "Set DEMO_E2E_PASSWORD outside the repository to run against Supabase")

const cases = [
  { email: "student-college@edumentor.example.test", institution: "fc873e9b-1694-f3f5-a074-6176d1556782", group: "0685049a-a7d1-e99c-f29b-64e2be327637", attempt: "abb69fd3-5115-4d0e-8164-850e7f4e7328" },
  { email: "student-school@edumentor.example.test", institution: "3c728604-99ca-880b-105c-fbfa6ecdbeb0", group: "fa8f7bbd-e14c-6f47-dc70-fbd65993826d", attempt: "9e77d4a7-8d64-451c-a147-383acfa82b42" },
] as const

for (const item of cases) {
  test(`${item.email} signs in and reads the released exam result`, async ({ page }) => {
    await page.goto("/", { waitUntil: "domcontentloaded" })
    await page.getByLabel("Correo electrónico").fill(item.email)
    await page.getByLabel("Ingresar con contraseña").check()
    await page.locator('input[type="password"]').fill(password!)
    await page.getByRole("button", { name: "Ingresar" }).click()
    await expect(page.locator("header")).toContainText(item.email)
    await page.getByRole("link", { name: /DEMO 2026 (Colegio|Escuela) Piloto/ }).click()
    await page.getByRole("link", { name: "Aula virtual" }).click()
    await page.getByRole("link", { name: "AULA-DEMO-1" }).click()
    await page.getByText("Intentos y resultados").click()
    await page.getByRole("link", { name: /Resultado publicado/ }).click()
    await expect(page.getByText("Resultado publicado")).toBeVisible()
  })
}
