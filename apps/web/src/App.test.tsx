import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { afterEach, beforeEach, expect, test, vi } from "vitest"
import { ThemeProvider } from "./components/theme-provider"
import { App } from "./App"
import { institutionSchema } from "./services/institutional"
import i18n from "./i18n/config"

let userNumber = 0
let userId: string
let signedIn: boolean

vi.mock("./features/auth/provider", () => ({
  AuthProvider: ({ children }: { children: React.ReactNode }) => children,
  useAuth: () => ({ session: signedIn ? { user: { id: userId, email: "user@example.test" } } : null, loading: false }),
}))

beforeEach(async () => {
  signedIn = true
  userId = `c2df1ad8-8e6b-48c3-a38c-${String(++userNumber).padStart(12, "0")}`
  window.history.pushState({}, "", "/")
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
  await i18n.changeLanguage("es-CR")
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test("shows a student's academic history directly in the sidebar", async () => {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url.endsWith("/me/context")) return Response.json({
      organizations: [],
      institutions: [{ id: userId, name: "CTP de Acosta", status: "active" }],
    })
    if (url.endsWith("/my/attendance")) return Response.json([])
    if (url.endsWith("/me/platform-capabilities")) return Response.json({ can_verify_organizations: false })
    return Response.json({}, { status: 404 })
  }))
  render(<ThemeProvider><App /></ThemeProvider>)

  const history = await screen.findByRole("link", { name: i18n.t("students:myAcademicRecord") })
  expect(history.getAttribute("href")).toBe(`/institutions/${userId}/my-record`)
})

test("redirects a teacher who opens an organization's catalog directly", async () => {
  const organizationId = "c83e429c-2345-4a95-b15b-81b1230f5215"
  const request = vi.fn(async (url: string) => {
    if (url.endsWith("/me/context")) return Response.json({
      organizations: [],
      institutions: [{ id: userId, name: "Colegio Central", status: "active", has_teacher_role: true }],
    })
    if (url.endsWith("/me/platform-capabilities")) return Response.json({ can_verify_organizations: false })
    return Response.json({}, { status: 404 })
  })
  vi.stubGlobal("fetch", request)
  window.history.pushState({}, "", `/organizations/${organizationId}/academic-catalog`)
  render(<ThemeProvider><App /></ThemeProvider>)

  await waitFor(() => expect(window.location.pathname).toBe("/"))
  expect(request.mock.calls.some(([url]) => url.includes("/academic-catalog"))).toBe(false)
})

test("redirects when the API denies access to another classroom in the same institution", async () => {
  const groupId = "b2d2a078-ad15-43d4-8f14-1408ca271176"
  const request = vi.fn(async (url: string) => {
    if (url.endsWith("/me/context")) return Response.json({
      organizations: [],
      institutions: [{ id: userId, name: "Colegio Central", status: "active", has_teacher_role: true }],
    })
    if (url.endsWith("/me/platform-capabilities")) return Response.json({ can_verify_organizations: false })
    if (url.endsWith(`/classrooms/${groupId}/access`)) return Response.json({}, { status: 403 })
    return Response.json({}, { status: 404 })
  })
  vi.stubGlobal("fetch", request)
  window.history.pushState({}, "", `/institutions/${userId}/classrooms/${groupId}`)
  render(<ThemeProvider><App /></ThemeProvider>)

  await waitFor(() => expect(window.location.pathname).toBe("/"))
  expect(request.mock.calls.some(([url]) => url.endsWith(`/classrooms/${groupId}/access`))).toBe(true)
})

test("shows login progress, prevents a second submission and keeps the email on error", async () => {
  signedIn = false
  window.history.pushState({}, "", "/admin")
  let finishLogin!: (response: Response) => void
  const login = new Promise<Response>(resolve => { finishLogin = resolve })
  const request = vi.fn(() => login)
  vi.stubGlobal("fetch", request)
  render(<ThemeProvider><App /></ThemeProvider>)
  const email = screen.getByLabelText(i18n.t("email"))
  fireEvent.change(email, { target: { value: "user@example.test" } })
  fireEvent.change(screen.getByLabelText(i18n.t("password")), { target: { value: "example-password" } })
  const button = screen.getByRole("button", { name: i18n.t("signIn") })
  const form = button.closest("form")!
  fireEvent.submit(form)
  const pending = await screen.findByRole("button", { name: "Iniciando sesión…" })
  expect(pending).toHaveProperty("disabled", true)
  expect(pending.getAttribute("aria-busy")).toBe("true")
  fireEvent.submit(form)
  expect(request).toHaveBeenCalledTimes(1)
  finishLogin(Response.json({}, { status: 401 }))
  expect((await screen.findByRole("alert")).textContent).toBe(i18n.t("requestError"))
  expect(email).toHaveProperty("value", "user@example.test")
  expect(screen.getByRole("button", { name: i18n.t("signIn") })).toHaveProperty("disabled", false)
})

test("accepts PostgreSQL UUIDs from synthetic institution records", () => {
  expect(institutionSchema.parse({ id: "fc873e9b-1694-f3f5-a074-6176d1556782", name: "DEMO Colegio", status: "active", governing_organization_id: "41bdeb3f-df0c-4b17-a16f-78ad1a81df34" }).id).toBe("fc873e9b-1694-f3f5-a074-6176d1556782")
})

test("opens the family workspace and lets the designated guardian accept a transfer", async () => {
  const id = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
  const center = { id, name: "Colegio Central", institution_type: "college", official_code: null, jurisdiction: null, map_coordinates: null }
  const destination = { ...center, id: "b9a0fa94-277c-4ea2-971d-8705cdd85244", name: "Liceo de destino" }
  const decidedAt = "2026-12-01T12:00:00Z"
  const transfer = {
    id, student_name: "Ana Mora", source: center, destination,
    section: { id, name: "7-A", period: "2026", level: "7" },
    status: "awaiting_guardian_confirmation", created_at: decidedAt, decided_at: decidedAt,
    expires_at: "2026-12-31T12:00:00Z", expired: false, decision_note: null, completed_at: null,
  }
  let completed = false
  const request = vi.fn(async (url: string, init?: RequestInit) => {
    if (url.includes("/me/context")) return Response.json({ organizations: [], institutions: [
      { id, name: center.name, status: "active", has_guardian_role: true, guardian_only: true, can_manage_academic: false },
    ] })
    if (url.includes("/me/platform-capabilities")) return Response.json({ can_verify_organizations: false })
    if (url.includes("/guardians/me/students")) return Response.json([])
    if (url.endsWith("/confirm") && init?.method === "POST") {
      completed = true
      return Response.json({ ...transfer, status: "completed", completed_at: decidedAt })
    }
    if (url.includes("/guardians/me/transfers?")) {
      return Response.json([completed ? { ...transfer, status: "completed", completed_at: decidedAt } : transfer])
    }
    return Response.json({}, { status: 403 })
  })
  vi.stubGlobal("fetch", request)
  window.history.pushState({}, "", "/classrooms")
  render(<ThemeProvider><App /></ThemeProvider>)
  await screen.findByRole("heading", { name: "Mis hijos" })
  expect(window.location.pathname).toBe(`/institutions/${id}/guardians`)
  for (const name of ["Aulas", "Solicitudes", "Instituciones"]) {
    expect(screen.queryByRole("link", { name })).toBeNull()
  }
  expect(screen.queryByRole("button", { name: "Procesos" })).toBeNull()
  fireEvent.click(screen.getByRole("link", { name: "Traslados" }))
  const requestCard = within(await screen.findByRole("article"))
  expect(requestCard.getByText("Origen")).toBeTruthy()
  expect(requestCard.getByText("Colegio Central")).toBeTruthy()
  expect(requestCard.getByText("Destino")).toBeTruthy()
  expect(requestCard.getAllByText("Liceo de destino")).toHaveLength(1)
  fireEvent.click(requestCard.getByRole("button", { name: "Aceptar y confirmar traslado" }))
  const dialog = within(await screen.findByRole("alertdialog"))
  fireEvent.click(dialog.getByRole("button", { name: "Confirmar" }))
  await waitFor(() => expect(request).toHaveBeenCalledWith(
    expect.stringContaining(`/guardians/me/transfers/${id}/confirm`),
    expect.objectContaining({ method: "POST", body: JSON.stringify({ decided_at: decidedAt }) }),
  ))
  await screen.findByRole("link", { name: /Liceo de destino/ })
  expect(screen.queryByRole("button", { name: "Aceptar y confirmar traslado" })).toBeNull()
})

test("shows student search and transfer processes only for institutions the account manages", async () => {
  const managed = "fc873e9b-1694-f3f5-a074-6176d1556782"
  const other = "3c728604-99ca-880b-105c-fbfa6ecdbeb0"
  const requests = vi.fn().mockImplementation(async (url: string) => {
    if (url.includes("/me/context")) return Response.json({ organizations: [], institutions: [
      { id: managed, name: "Colegio Central", status: "active", can_manage_academic: true },
      { id: other, name: "Centro sin gestión", status: "active", can_manage_academic: false },
    ] })
    if (url.endsWith("/academic/capabilities")) return Response.json({ manage: url.includes(managed), my_groups: false })
    if (url.includes("/profiles/me")) return Response.json({ id: managed, email: "user@example.test" })
    return new Response("{}", { status: 403 })
  })
  vi.stubGlobal("fetch", requests)
  render(<ThemeProvider><App/></ThemeProvider>)
  fireEvent.click(await screen.findByRole("button", { name: "Estudiantes" }))
  expect(await screen.findByRole("link", { name: "Buscar estudiantes" })).toHaveProperty("pathname", `/institutions/${managed}/students/search`)
  expect(screen.queryByRole("link", { name: "Traslados" })).toBeNull()
  fireEvent.click(screen.getByRole("button", { name: "Procesos" }))
  expect(await screen.findByRole("link", { name: "Traslados" })).toHaveProperty("pathname", `/institutions/${managed}/students/transfers`)
  expect(screen.queryByRole("link", { name: "Directorio de estudiantes" })).toBeNull()
  const navigation = screen.getByRole("navigation", { name: "Navegación principal" })
  expect(within(navigation).queryByRole("link", { name: "Centro sin gestión" })).toBeNull()
  expect(requests.mock.calls.some(([url]) => String(url).endsWith("/academic/capabilities"))).toBe(false)
})

test("navigates to an organization and renders its real API result", async () => {
  const id = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
  const fetchMock = vi.fn().mockImplementation(async (request: string | Request) => {
    const url = typeof request === "string" ? request : request.url
    const data = url.includes("profiles/me") ? { id, email: "user@example.test" } : url.includes("me/context") ? { organizations: [{ id, name: "Organización piloto", status: "active" }], institutions: [] } : [{ id, name: "Escuela Central", status: "active", governing_organization_id: id }]
    return new Response(JSON.stringify(data), { status: 200, headers: { "Content-Type": "application/json" } })
  })
  vi.stubGlobal("fetch", fetchMock)
  render(<ThemeProvider><App/></ThemeProvider>)
  expect(await screen.findByRole("link", { name: "Organización piloto" })).toHaveProperty("pathname", `/organizations/${id}`)
  fireEvent.click(screen.getByText("Abrir ámbito", { exact: true }))
  fireEvent.change(screen.getByLabelText("Identificador"), { target: { value: id } })
  fireEvent.click(screen.getByRole("button", { name: "Abrir" }))
  expect(await screen.findByText("Escuela Central")).toBeTruthy()
  expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining(`/organizations/${id}/institutions`), expect.objectContaining({ headers: expect.objectContaining({ "x-edumentor-request": "1" }) }))
})

test("redirects from a forbidden institution and keeps language and theme controls", async () => {
  const id = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
  vi.stubGlobal("fetch", vi.fn().mockImplementation(async (url: string) => url.includes("profiles/me") ? Response.json({ id, email: "user@example.test" }) : new Response("{}", { status: 403 })))
  window.history.pushState({}, "", `/institutions/${id}`)
  render(<ThemeProvider><App/></ThemeProvider>)
  await waitFor(() => expect(window.location.pathname).toBe("/"))
  fireEvent.click(screen.getByRole("button", { name: "Mi cuenta" }))
  fireEvent.click(await screen.findByRole("menuitem", { name: "Configuración" }))
  await screen.findByRole("heading", { name: "Configuración" })
  expect(window.location.pathname).toBe("/settings")
  fireEvent.change(screen.getByLabelText("Idioma"), { target: { value: "en" } })
  await waitFor(() => expect(screen.getByRole("heading", { name: "Settings" })).toBeTruthy())
  fireEvent.change(screen.getByLabelText("Theme"), { target: { value: "dark" } })
  expect(localStorage.getItem("theme")).toBe("dark")
})

test("organization authority sees institution summary without staff access", async () => {
  const id = "fc873e9b-1694-f3f5-a074-6176d1556782"
  const fetchMock = vi.fn().mockImplementation(async (url: string) => {
    if (url.includes("/profiles/me")) return new Response(JSON.stringify({ id: "c2df1ad8-8e6b-48c3-a38c-6178e60daf75", email: "authority@example.test" }), { status: 200 })
    if (url.endsWith(`/institutions/${id}`)) return new Response(JSON.stringify({ id, name: "DEMO Colegio", institution_type: "colegio", status: "active", governing_organization_id: "41bdeb3f-df0c-4b17-a16f-78ad1a81df34", director_user_id: null }), { status: 200 })
    return new Response("{}", { status: 403 })
  })
  vi.stubGlobal("fetch", fetchMock)
  window.history.pushState({}, "", `/institutions/${id}`)
  render(<ThemeProvider><App/></ThemeProvider>)
  expect(await screen.findByRole("heading", { name: "DEMO Colegio", level: 1 })).toBeTruthy()
  fireEvent.click(screen.getByRole("link", { name: "Equipo administrativo" }))
  expect(await screen.findByText(/Tu cuenta no tiene permiso para consultar el equipo administrativo/)).toBeTruthy()
  expect(screen.queryByRole("button", { name: "Invitar" })).toBeNull()
})
