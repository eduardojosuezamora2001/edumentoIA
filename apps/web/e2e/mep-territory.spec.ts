import { expect, test, type Page } from "@playwright/test"

const organization = { id: "41bdeb3f-df0c-4b17-a16f-78ad1a81df34", name: "MEP", status: "active", organization_type: "MEP" }
const user = { id: "c5cf6abd-04a4-40dc-a639-cdcaf3910b1c", email: "authority-a@edumentor.example.test" }
const north = { id: "c2df1ad8-8e6b-48c3-a38c-6178e60daf75", code: "DRE-N", name: "Regional Norte" }
const south = { id: "8e7cf206-bfb3-46c2-903c-218cc9f4542d", code: "DRE-S", name: "Regional Sur" }
const circuitOne = { id: "324069bd-5a7f-4e5b-995e-439e461b95ff", code: "01", name: "Circuito Central" }
const circuitTwo = { id: "ab6e1a5e-2ca2-49a9-a88b-d522fee47ac6", code: "02", name: "Circuito Litoral" }
const college = { id: "c19ec323-6b16-4657-8adb-42ad26aa6760", name: "Colegio Central", status: "active", institution_type: "Colegio", official_code: "COL-01", governing_organization_id: organization.id, organization_name: organization.name, circuit_id: circuitOne.id, circuit_name: circuitOne.name }
const school = { ...college, id: "fc873e9b-1694-f3f5-a074-6176d1556782", name: "Escuela Litoral", official_code: "ESC-02", circuit_id: circuitTwo.id, circuit_name: circuitTwo.name, institution_type: "Escuela" }
const root = `/organizations/${organization.id}`
const regional = `${root}/regional-directorates/${north.id}`

async function mockApi(page: Page, empty = false) {
  const directoryRequests: URL[] = []
  const legacyRequests: URL[] = []
  await page.addInitScript(() => localStorage.setItem("language", "es-CR"))
  await page.route("**/api/v1/**", async route => {
    const url = new URL(route.request().url())
    const path = url.pathname
    if (path.endsWith("/auth/session")) return route.fulfill({ json: { user } })
    if (path.endsWith("/profiles/me")) return route.fulfill({ json: user })
    if (path.endsWith("/me/context")) return route.fulfill({ json: { organizations: [organization], institutions: [] } })
    if (path.endsWith("/me/platform-capabilities")) return route.fulfill({ json: { can_verify_organizations: false } })
    if (path.endsWith(`${root}/regional-directorates`)) return route.fulfill({ json: { items: empty ? [] : [north, south], can_manage_catalog: true, can_view_unassigned: true } })
    if (path.endsWith(regional)) return route.fulfill({ json: { ...north, circuits: [circuitOne, circuitTwo] } })
    if (path.includes("/regional-directorates/")) return route.fulfill({ status: 404, json: { detail: "Unavailable" } })
    if (path.endsWith(`${root}/institutions`)) {
      legacyRequests.push(url)
      return route.fulfill({ json: [{ ...school, name: "Centro demo sin circuito" }] })
    }
    if (path.endsWith("/me/institution-directory")) {
      const params = url.searchParams
      if (!params.has("regional_directorate_id")) return route.fulfill({ json: { items: [college], next_cursor: null } })
      directoryRequests.push(url)
      const filtered = params.get("circuit_id") === circuitTwo.id && (!params.get("search") || params.get("search") === "Litoral")
      const secondPage = params.get("cursor") === "north-page-two"
      return route.fulfill({ json: { items: filtered || secondPage ? [school] : [college], next_cursor: filtered || secondPage ? null : "north-page-two" } })
    }
    if (path.endsWith(`/institutions/${school.id}`)) return route.fulfill({ json: { ...school, director_user_id: null, regional_directorate_id: north.id, regional_directorate_name: north.name, can_browse_region: true } })
    if (path.endsWith("/staff")) return route.fulfill({ status: 403, json: { detail: "Unavailable" } })
    return route.fulfill({ json: [] })
  })
  return { directoryRequests, legacyRequests }
}

test("navigates from the MEP through a region and keeps circuit filters scoped", async ({ page }, info) => {
  const { directoryRequests, legacyRequests } = await mockApi(page)
  await page.goto(root, { waitUntil: "domcontentloaded" })
  await expect(page.getByRole("heading", { name: "Direcciones Regionales de Educación" })).toBeVisible()
  await expect(page.getByRole("main").getByRole("link", { name: "Catálogo académico de la organización" })).toHaveCount(0)
  await expect(page.getByRole("link", { name: college.name })).toHaveCount(0)
  expect(legacyRequests).toHaveLength(0)
  await page.screenshot({ path: info.outputPath("mep-region-directory.png") })

  const northLink = page.getByRole("link", { name: /Regional Norte/ })
  await northLink.focus()
  await page.keyboard.press("Enter")
  await expect(page.getByRole("heading", { name: north.name })).toBeVisible()
  await expect(page.getByRole("link", { name: college.name })).toBeVisible()
  await page.getByRole("button", { name: "Siguiente" }).click()
  await expect(page.getByText("Página 2")).toBeVisible()
  await page.getByLabel("Circuito educativo", { exact: true }).selectOption(circuitTwo.id)
  await expect(page).toHaveURL(new RegExp(`circuit_id=${circuitTwo.id}`))
  await expect(page.getByText("Página 1")).toBeVisible()
  await expect(page.getByRole("link", { name: college.name })).toHaveCount(0)
  await page.getByRole("searchbox", { name: "Nombre o código" }).fill("Litoral")
  const searchApplied = page.waitForRequest(request => new URL(request.url()).searchParams.get("search") === "Litoral")
  await page.getByRole("button", { name: "Aplicar filtros" }).click()
  await searchApplied
  await expect(page.getByRole("link", { name: school.name })).toBeVisible()
  await expect(page.getByText("Página 1")).toBeVisible()
  const { searchParams } = directoryRequests.at(-1)!
  expect(searchParams.get("organization_id")).toBe(organization.id)
  expect(searchParams.get("regional_directorate_id")).toBe(north.id)
  expect(searchParams.get("circuit_id")).toBe(circuitTwo.id)
  expect(searchParams.get("search")).toBe("Litoral")
  expect(searchParams.has("cursor")).toBe(false)
  await expect(page.getByRole("link", { name: college.name })).toHaveCount(0)
  const sharedUrl = page.url()
  await page.reload()
  await expect(page.getByLabel("Circuito educativo", { exact: true })).toHaveValue(circuitTwo.id)
  await expect(page.getByRole("searchbox", { name: "Nombre o código" })).toHaveValue("Litoral")
  await expect(page.getByRole("link", { name: school.name })).toBeVisible()
  expect(page.url()).toBe(sharedUrl)
  await page.screenshot({ path: info.outputPath("regional-centers.png") })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(await page.evaluate(() => innerWidth))
  if (info.project.name === "desktop") {
    await page.setViewportSize({ width: 768, height: 900 })
    await page.screenshot({ path: info.outputPath("regional-centers-tablet.png") })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(768)
    await page.setViewportSize({ width: 1440, height: 900 })
  }

  await page.getByRole("link", { name: school.name }).click()
  const path = page.getByRole("navigation", { name: "Ruta territorial" })
  await expect(page.getByRole("heading", { name: school.name, level: 1 })).toBeVisible()
  await expect(path.getByRole("link", { name: north.name })).toBeVisible()
  await path.getByRole("link", { name: circuitTwo.name }).click()
  await expect(page.getByLabel("Circuito educativo", { exact: true })).toHaveValue(circuitTwo.id)
  await page.getByRole("button", { name: "Limpiar filtros" }).click()
  await expect(page.getByLabel("Circuito educativo", { exact: true })).toHaveValue("")
  await expect(page.getByRole("link", { name: college.name })).toBeVisible()
})

test("separates centers with no verified circuit and handles inaccessible regions", async ({ page }) => {
  const { legacyRequests, directoryRequests } = await mockApi(page, true)
  await page.goto(root)
  await expect(page.getByText("No hay regionales disponibles")).toBeVisible()
  await page.getByRole("link", { name: "Centros sin adscripción verificada" }).click()
  await expect(page.getByRole("link", { name: "Centro demo sin circuito" })).toBeVisible()
  expect(legacyRequests.at(-1)?.searchParams.get("unassigned")).toBe("true")
  await page.goto(`${root}/regional-directorates/${south.id}`)
  await expect(page.getByRole("alert")).toHaveText("Este ámbito territorial no está disponible para tu cuenta.")
  expect(directoryRequests).toHaveLength(0)
})

test("central authority creates a region and a circuit from their respective screens", async ({ page }) => {
  await mockApi(page, true)
  let regionCreated = false
  let circuitCreated = false
  await page.route(`**/api/v1${root}/regional-directorates`, async route => {
    if (route.request().method() === "POST") {
      expect(route.request().postDataJSON()).toMatchObject({ code: north.code, name: north.name })
      regionCreated = true
      return route.fulfill({ status: 201, json: north })
    }
    return route.fulfill({ json: { items: regionCreated ? [north] : [], can_manage_catalog: true, can_view_unassigned: true, can_manage_territory: true } })
  })
  await page.route(`**/api/v1${regional}`, route => route.fulfill({ json: { ...north, circuits: circuitCreated ? [circuitOne] : [], can_manage_territory: true } }))
  await page.route(`**/api/v1${regional}/circuits`, route => {
    expect(route.request().method()).toBe("POST")
    expect(route.request().postDataJSON()).toMatchObject({ code: circuitOne.code, name: circuitOne.name })
    circuitCreated = true
    return route.fulfill({ status: 201, json: circuitOne })
  })

  await page.goto(root)
  await page.getByRole("button", { name: "Crear regional" }).click()
  const modal = page.getByRole("dialog")
  await modal.getByLabel("Código", { exact: true }).fill(north.code)
  await modal.getByLabel("Nombre", { exact: true }).fill(north.name)
  await modal.getByRole("button", { name: "Crear", exact: true }).click()
  await expect(modal).toHaveCount(0)
  await page.getByRole("link", { name: /Regional Norte/ }).click()
  await page.getByRole("button", { name: "Crear circuito" }).click()
  await modal.getByLabel("Código", { exact: true }).fill(circuitOne.code)
  await modal.getByLabel("Nombre", { exact: true }).fill(circuitOne.name)
  await modal.getByRole("button", { name: "Crear", exact: true }).click()
  await expect(modal).toHaveCount(0)
  await expect(page.getByLabel("Circuito educativo", { exact: true }).locator("option")).toHaveText(["Todos los circuitos disponibles", "01 · Circuito Central"])
})

test("central authority can manage an administrator while the director is read only", async ({ page }) => {
  await mockApi(page)
  const administrator = {
    id: "09ca4b6d-ecfb-45f3-a43f-86e506b2896c", user_id: "7c629872-d7ea-4dd0-9d6b-5d73caae1859",
    email: "administrator@edumentor.example.test", roles: ["administrator"], status: "active",
    can_suspend: true, can_reactivate: false, can_revoke: true,
  }
  const director = {
    id: "1bac8d95-7fa4-4751-a48d-b98b263c720e", user_id: "351912a3-f044-42c4-818c-c6abafe62652",
    email: "director@edumentor.example.test", roles: ["director"], status: "active",
  }
  const path = `/institutions/${school.id}`
  await page.route(`**/api/v1${path}/staff`, route => route.fulfill({ json: [administrator, director] }))
  await page.route(`**/api/v1${path}/staff-capabilities`, route => route.fulfill({ json: { invite_roles: ["administrator"] } }))
  await page.route(`**/api/v1${path}/staff/${administrator.id}`, async route => {
    expect(route.request().method()).toBe("PATCH")
    expect(route.request().postDataJSON()).toEqual({ status: "suspended" })
    administrator.status = "suspended"
    administrator.can_suspend = false
    administrator.can_reactivate = true
    await route.fulfill({ json: { id: administrator.id, status: administrator.status } })
  })
  await page.goto(path)
  const navigation = page.getByRole("navigation", { name: "Institución", exact: true })
  await navigation.getByRole("button", { name: "Recursos académicos" }).click()
  await expect(page.getByRole("link", { name: /^Currículo y fuentes/ })).toHaveAttribute("href", `${path}/curriculum`)
  await expect(page.getByRole("link", { name: /^Mis aulas/ })).toHaveAttribute("href", `${path}/classrooms`)
  await page.keyboard.press("Escape")
  await navigation.getByRole("link", { name: "Equipo administrativo" }).click()
  await expect(page).toHaveURL(/section=staff$/)
  await expect(page.getByText(director.email)).toBeVisible()
  await expect(page.getByRole("button", { name: `Suspender ${director.email}` })).toHaveCount(0)
  await page.getByRole("button", { name: `Suspender ${administrator.email}` }).click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Confirmar" }).click()
  await expect(page.getByRole("button", { name: `Reactivar ${administrator.email}` })).toBeVisible()
})

test("central authority registers a center and assigns a circuit from the regional directory", async ({ page }) => {
  await mockApi(page)
  const management = { grant: true, assign: true, review: true, create_center: true, propose: false, director: true }
  await page.route(`**/api/v1${regional}`, route => route.fulfill({ json: { ...north, circuits: [circuitOne, circuitTwo], management } }))
  await page.route(`**/api/v1${root}/institutions`, route => {
    expect(route.request().headers()["idempotency-key"]).toBeTruthy()
    expect(route.request().postDataJSON()).toEqual({
      name: "Escuela ficticia", institution_type: "school", official_code: null, circuit_id: circuitTwo.id,
    })
    return route.fulfill({ status: 201, json: school })
  })
  await page.route(`**/api/v1${root}/institutions/${college.id}/circuit-assignment`, route => {
    expect(route.request().postDataJSON()).toEqual({ circuit_id: circuitTwo.id, reason: "Corrección de adscripción" })
    return route.fulfill({ json: { id: circuitTwo.id } })
  })
  await page.goto(regional)
  await page.getByRole("button", { name: "Crear institución" }).click()
  const modal = page.getByRole("dialog")
  await modal.getByLabel("Nombre", { exact: true }).fill("Escuela ficticia")
  await modal.getByLabel("Tipo de institución").fill("school")
  await modal.getByLabel("Circuito educativo").selectOption(circuitTwo.id)
  await modal.getByRole("button", { name: "Enviar solicitud" }).click()
  await expect(modal).toHaveCount(0)
  await page.getByRole("button", { name: "Asignar circuito" }).click()
  await modal.getByLabel("Dirección Regional de Educación", { exact: true }).selectOption(north.id)
  await modal.getByLabel("Circuito educativo").selectOption(circuitTwo.id)
  await modal.getByLabel("Motivo", { exact: true }).fill("Corrección de adscripción")
  await modal.getByRole("button", { name: "Enviar solicitud" }).click()
  await expect(modal).toHaveCount(0)
})

test("central authority can open institution registration directly from the MEP page", async ({ page }) => {
  await mockApi(page)
  await page.route(`**/api/v1${root}/regional-directorates`, route => route.fulfill({ json: {
    items: [north], can_manage_catalog: true, can_view_unassigned: true,
    management: { grant: false, assign: false, review: false, create_center: true, propose: false, director: false },
  } }))
  await page.goto(root, { waitUntil: "domcontentloaded" })
  await page.getByRole("button", { name: "Crear institución" }).click()
  const dialog = page.getByRole("dialog")
  await dialog.getByLabel("Dirección Regional de Educación").selectOption(north.id)
  await expect(dialog.getByLabel("Circuito educativo").locator("option", { hasText: circuitOne.name })).toHaveCount(1)
})

test("regional authority proposes center registration without central controls", async ({ page }) => {
  await mockApi(page)
  const management = { grant: false, assign: false, review: false, create_center: false, propose: true, director: false }
  await page.route(`**/api/v1${regional}`, route => route.fulfill({ json: { ...north, circuits: [circuitOne, circuitTwo], management } }))
  await page.route(`**/api/v1${root}/territorial-proposals`, route => {
    expect(route.request().postDataJSON()).toEqual({
      kind: "register", reason: "Propuesta regional verificada",
      institution: { name: "Escuela ficticia", institution_type: "school", official_code: null, circuit_id: circuitOne.id },
    })
    return route.fulfill({ status: 201, json: { id: school.id } })
  })
  await page.goto(regional)
  await page.getByRole("button", { name: "Proponer alta de centro" }).click()
  await expect(page.getByRole("button", { name: "Crear institución" })).toHaveCount(0)
  const modal = page.getByRole("dialog")
  await modal.getByLabel("Nombre", { exact: true }).fill("Escuela ficticia")
  await modal.getByLabel("Tipo de institución").fill("school")
  await modal.getByLabel("Circuito educativo").selectOption(circuitOne.id)
  await modal.getByLabel("Motivo", { exact: true }).fill("Propuesta regional verificada")
  await modal.getByRole("button", { name: "Enviar solicitud" }).click()
  await expect(modal).toHaveCount(0)
})

test("candidate can accept a director appointment from requests", async ({ page }) => {
  await mockApi(page)
  const transferId = "09ca4b6d-ecfb-45f3-a43f-86e506b2896c"
  let accepted = false
  await page.route("**/api/v1/me/director-transfers", route => route.fulfill({ json: [{
    id: transferId, institution_id: school.id, institution_name: school.name, candidate_user_id: user.id,
    reason: "Designación de prueba",
    status: accepted ? "awaiting_approval" : "awaiting_acceptance",
    action: accepted ? null : "accept",
  }] }))
  await page.route(`**/api/v1/director-transfers/${transferId}/accept`, route => {
    expect(route.request().method()).toBe("POST")
    accepted = true
    return route.fulfill({ json: { id: transferId } })
  })
  await page.goto("/requests")
  await page.getByRole("button", { name: "Aceptar designación" }).click()
  await page.getByRole("alertdialog").getByRole("button", { name: "Confirmar" }).click()
  await expect(page.getByText("Pendiente de aprobación")).toBeVisible()
  await expect(page.getByRole("button", { name: "Aprobar designación" })).toHaveCount(0)
})

test("central authority delegates a circuit and resolves a regional proposal", async ({ page }) => {
  await mockApi(page)
  const management = { grant: true, assign: true, review: true, create_center: true, propose: false, director: true }
  const target = "7c629872-d7ea-4dd0-9d6b-5d73caae1859"
  const grantId = "09ca4b6d-ecfb-45f3-a43f-86e506b2896c"
  const proposalId = "a7cdaac8-6cd0-4f09-b021-965faec97238"
  let granted = false
  let approved = false
  await page.route(`**/api/v1${root}/regional-directorates`, route => route.fulfill({ json: {
    items: [north], can_manage_catalog: true, can_view_unassigned: true, management,
  } }))
  await page.route(`**/api/v1${root}/territorial-grants`, route => {
    const grant = { id: grantId, user_id: target, regional_directorate_id: null, circuit_id: circuitOne.id, profile: "mep_circuit", expires_at: null, revoked_at: null }
    if (route.request().method() === "POST") {
      expect(route.request().postDataJSON()).toMatchObject({ user_id: target, profile: "mep_circuit", circuit_id: circuitOne.id, evidence_ref: "Evidencia ficticia" })
      granted = true
      return route.fulfill({ json: grant })
    }
    return route.fulfill({ json: granted ? [grant] : [] })
  })
  await page.route(`**/api/v1${root}/territorial-proposals`, route => route.fulfill({ json: [{
    id: proposalId, status: approved ? "approved" : "pending", reason: "Alta solicitada",
    resolution_reason: approved ? "Verificación completa" : null, result_id: approved ? school.id : null,
    payload: { kind: "register", institution: { name: school.name, institution_type: "school", circuit_id: circuitOne.id } },
  }] }))
  await page.route(`**/api/v1${root}/territorial-proposals/${proposalId}/review`, route => {
    expect(route.request().postDataJSON()).toEqual({ decision: "approve", reason: "Verificación completa" })
    approved = true
    return route.fulfill({ json: { id: proposalId } })
  })
  await page.goto(root)
  const modal = page.getByRole("dialog")
  await page.getByRole("button", { name: "Delegar autoridad territorial" }).click()
  await modal.getByLabel("ID de cuenta verificada").fill(target)
  await modal.getByLabel("Perfil territorial").selectOption("mep_circuit")
  await modal.getByLabel("Dirección Regional de Educación").selectOption(north.id)
  await modal.getByLabel("Circuito educativo").selectOption(circuitOne.id)
  await modal.getByLabel("Referencia de verificación").fill("Evidencia ficticia")
  await modal.getByRole("button", { name: "Enviar solicitud" }).click()
  await expect(page.getByText(target)).toBeVisible()
  await page.getByRole("button", { name: "Aprobar propuesta" }).click()
  await modal.getByLabel("Motivo", { exact: true }).fill("Verificación completa")
  await modal.getByRole("button", { name: "Enviar solicitud" }).click()
  await expect(page.getByText("Aprobada", { exact: true })).toBeVisible()
})
