import { expect, test } from "@playwright/test"

const mep = "41bdeb3f-df0c-4b17-a16f-78ad1a81df34"
const standard = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
const restricted = "8e7cf206-bfb3-46c2-903c-218cc9f4542d"
const user = { id: "c5cf6abd-04a4-40dc-a639-cdcaf3910b1c", email: "authority@example.test" }

test("shows educational fields only for the matching organization", async ({ page }, testInfo) => {
  await page.addInitScript(() => {
    localStorage.setItem("language", "es-CR")
    localStorage.setItem("theme", "dark")
  })
  await page.route("**/api/v1/**", async (route) => {
    const path = new URL(route.request().url()).pathname
    if (path.endsWith("/auth/session")) return route.fulfill({ json: { user } })
    if (path.endsWith("/profiles/me")) return route.fulfill({ json: user })
    if (path.endsWith("/me/context")) {
      return route.fulfill({ json: { organizations: [
        { id: mep, name: "MEP", status: "active", organization_type: "MEP", can_manage_catalog: true },
        { id: standard, name: "Organización estándar", status: "active", organization_type: "OTHER", can_manage_catalog: true },
        { id: restricted, name: "Organización sin permiso", status: "active", organization_type: "OTHER", can_manage_catalog: false },
      ], institutions: [] } })
    }
    if (path.endsWith("/cycles") && path.includes(mep)) {
      return route.fulfill({ json: [
        { code: "mep_cycle_1", grades: [1, 2, 3] },
        { code: "mep_cycle_3", grades: [7, 8, 9] },
      ] })
    }
    if (path.endsWith("/publication-capability")) return route.fulfill({ json: true })
    if (route.request().method() === "POST" && path.endsWith("/academic-catalog")) {
      return route.fulfill({ status: 201, json: { ...route.request().postDataJSON(), id: standard } })
    }
    return route.fulfill({ json: [] })
  })
  const title = "Catálogo académico de la organización"
  await page.goto("/", { waitUntil: "domcontentloaded" })
  if (testInfo.project.name === "mobile") {
    await page.getByRole("button", { name: "Alternar barra lateral" }).click()
  }
  const sidebar = page.getByRole("navigation", { name: "Navegación principal" })
  const catalogs = sidebar.getByRole("button", { name: "Catálogos" })
  const organizations = sidebar.getByRole("button", { name: "Organizaciones", exact: true })
  await organizations.click()
  await expect(sidebar.getByRole("link", { name: "MEP", exact: true })).toBeVisible()
  await organizations.click()
  await expect(organizations).toHaveAttribute("aria-expanded", "false")
  await expect(catalogs).toBeVisible()
  const mepCatalog = sidebar.getByRole("link", { name: "Catálogo académico de MEP" })
  await expect(mepCatalog).not.toBeVisible()
  if (testInfo.project.name === "desktop") {
    await catalogs.focus()
    await page.keyboard.press("Enter")
  } else {
    await catalogs.click()
  }
  await expect(catalogs).toHaveAttribute("aria-expanded", "true")
  await expect(sidebar.getByRole("link", { name: /Organización sin permiso/ })).toHaveCount(0)
  await mepCatalog.click()
  await expect(page).toHaveURL(new RegExp(`/organizations/${mep}/academic-catalog$`))
  await expect(page.getByRole("heading", { name: title })).toBeVisible()
  if (testInfo.project.name === "mobile") {
    await expect(sidebar).not.toBeVisible()
  } else {
    await expect(catalogs).toHaveAttribute("data-active")
  }
  await expect(page.getByRole("tab", { name: "Materia" })).toBeVisible()
  await page.screenshot({ path: testInfo.outputPath("catalog.png"), fullPage: true })
  await page.getByRole("button", { name: "Crear en el catálogo", exact: true }).click()
  const form = page.getByRole("dialog", { name: "Crear en el catálogo" })
  await expect(form).toBeVisible()
  await page.getByLabel("Ciclo educativo").selectOption("mep_cycle_1")
  await page.getByLabel("Grado", { exact: true }).selectOption("1")
  await expect(page.getByLabel("Grado", { exact: true })).toHaveValue("1")
  await expect(page.getByRole("spinbutton")).toHaveCount(0)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(await page.evaluate(() => innerWidth))
  await page.screenshot({ path: testInfo.outputPath("mep-catalog.png"), fullPage: true })
  if (testInfo.project.name === "desktop") {
    const original = page.viewportSize()!
    await page.setViewportSize({ width: 768, height: 1024 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    await page.screenshot({ path: testInfo.outputPath("mep-catalog-tablet.png"), fullPage: true })
    await page.setViewportSize(original)
  }
  await form.getByLabel("Código", { exact: true }).fill("ESP")
  await form.getByLabel("Nombre", { exact: true }).fill("Español")
  await form.getByLabel("Tipo", { exact: true }).selectOption("subject")
  const saved = page.waitForRequest(request =>
    request.method() === "POST" && new URL(request.url()).pathname.endsWith("/academic-catalog")
  )
  await form.getByRole("button", { name: "Crear en el catálogo" }).click()
  expect((await saved).postDataJSON()).toMatchObject({ cycle_code: "mep_cycle_1", grade_position: 1 })
  if (testInfo.project.name === "mobile") {
    await page.getByRole("button", { name: "Alternar barra lateral" }).click()
  } else {
    await page.getByRole("button", { name: "Alternar barra lateral" }).click()
    await expect(mepCatalog).not.toBeVisible()
    await catalogs.click()
  }
  await expect(mepCatalog).toHaveAttribute("aria-current", "page")
  await sidebar.getByRole("link", { name: "Catálogo académico de Organización estándar" }).click()
  await expect(page).toHaveURL(new RegExp(`/organizations/${standard}/academic-catalog$`))
  await expect(page.getByRole("button", { name: "Crear en el catálogo" })).toBeVisible()
  await page.getByRole("button", { name: "Crear en el catálogo", exact: true }).click()
  await expect(page.getByRole("dialog")).toBeVisible()
  await expect(page.getByLabel("Ciclo educativo")).toHaveCount(0)
  await expect(page.getByLabel("Grado", { exact: true })).toHaveCount(0)
})
