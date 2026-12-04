import { expect, test } from "@playwright/test"

const organization = { id: "41bdeb3f-df0c-4b17-a16f-78ad1a81df34", name: "MEP de prueba", status: "active" }
const user = { id: "c5cf6abd-04a4-40dc-a639-cdcaf3910b1c", email: "authority@example.test" }
const school = {
  id: "c2df1ad8-8e6b-48c3-a38c-6178e60daf75",
  name: "Colegio Central",
  status: "active",
  institution_type: "Colegio",
  official_code: "COL-01",
  governing_organization_id: organization.id,
  organization_name: organization.name,
}
const nextSchool = { ...school, id: "fc873e9b-1694-f3f5-a074-6176d1556782", name: "Escuela Norte" }

test("shows scopes and navigates filtered cursor pages", async ({ page, isMobile }, testInfo) => {
  await page.addInitScript(() => localStorage.setItem("language", "es-CR"))
  await page.route("**/api/v1/**", async route => {
    const url = new URL(route.request().url())
    if (url.pathname.endsWith("/auth/session")) return route.fulfill({ json: { user } })
    if (url.pathname.endsWith("/profiles/me")) return route.fulfill({ json: user })
    if (url.pathname.endsWith("/me/context")) {
      return route.fulfill({ json: { organizations: [organization], institutions: [] } })
    }
    if (url.pathname.endsWith("/me/platform-capabilities")) {
      return route.fulfill({ json: { can_verify_organizations: false } })
    }
    if (url.pathname.endsWith("/me/institution-directory")) {
      const search = url.searchParams.get("search")
      const cursor = url.searchParams.get("cursor")
      const items = search ? [nextSchool] : cursor ? [nextSchool] : [school]
      return route.fulfill({ json: { items, next_cursor: search || cursor ? null : "after-college" } })
    }
    return route.fulfill({ json: [] })
  })

  await page.goto("/", { waitUntil: "domcontentloaded" })
  if (isMobile) await page.getByRole("button", { name: "Alternar barra lateral" }).click()
  await page.getByRole("button", { name: "Selecciona una organización" }).click()
  await expect(page.getByRole("menuitem", { name: organization.name })).toBeVisible()
  await page.keyboard.press("Escape")
  await page.getByRole("link", { name: "Instituciones", exact: true }).click()
  await expect(page.getByRole("heading", { name: "Instituciones" })).toBeVisible()
  await expect(page.getByRole("link", { name: school.name })).toBeVisible()

  await page.getByRole("button", { name: "Siguiente" }).click()
  await expect(page.getByText("Página 2")).toBeVisible()
  await expect(page.getByRole("link", { name: nextSchool.name })).toBeVisible()
  await page.getByRole("button", { name: "Anterior" }).click()
  await expect(page.getByRole("link", { name: school.name })).toBeVisible()
  await page.getByRole("button", { name: "Siguiente" }).click()

  await page.getByRole("searchbox", { name: "Nombre o código" }).fill("Norte")
  const searchRequest = page.waitForRequest(req => new URL(req.url()).searchParams.get("search") === "Norte")
  await page.getByRole("button", { name: "Aplicar filtros" }).click()
  expect(new URL((await searchRequest).url()).searchParams.has("cursor")).toBe(false)
  await expect(page.getByText("Página 1")).toBeVisible()
  await expect(page.getByRole("link", { name: nextSchool.name })).toBeVisible()
  await expect(page.getByRole("searchbox")).toHaveValue("Norte")
  const sizeRequest = page.waitForRequest(req => new URL(req.url()).searchParams.get("limit") === "10")
  await page.getByLabel("Filas por página").selectOption("10")
  expect(new URL((await sizeRequest).url()).searchParams.get("search")).toBe("Norte")
  await page.screenshot({ path: testInfo.outputPath("institution-directory.png") })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(await page.evaluate(() => innerWidth))
})
