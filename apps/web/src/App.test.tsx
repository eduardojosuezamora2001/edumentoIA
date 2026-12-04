import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { afterEach, beforeEach, expect, test, vi } from "vitest"
import { ThemeProvider } from "./components/theme-provider"
import { App } from "./App"
import { institutionSchema } from "./features/institutional/api"
import i18n from "./i18n/config"

let userNumber = 0
let userId: string

vi.mock("./features/auth/provider", () => ({
  AuthProvider: ({ children }: { children: React.ReactNode }) => children,
  useAuth: () => ({ session: { user: { id: userId, email: "user@example.test" } }, loading: false }),
}))

beforeEach(async () => {
  userId = `c2df1ad8-8e6b-48c3-a38c-${String(++userNumber).padStart(12, "0")}`
  window.history.pushState({}, "", "/")
  vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }))
  await i18n.changeLanguage("es-CR")
})
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test("accepts PostgreSQL UUIDs from synthetic institution records", () => {
  expect(institutionSchema.parse({ id: "fc873e9b-1694-f3f5-a074-6176d1556782", name: "DEMO Colegio", status: "active", governing_organization_id: "41bdeb3f-df0c-4b17-a16f-78ad1a81df34" }).id).toBe("fc873e9b-1694-f3f5-a074-6176d1556782")
})

test("links to the student directory only for institutions the account manages", async () => {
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
  expect(await screen.findByRole("link", { name: "Directorio de estudiantes" })).toHaveProperty("pathname", `/institutions/${managed}/students`)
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

test("shows forbidden state and keeps language and theme controls", async () => {
  const id = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
  vi.stubGlobal("fetch", vi.fn().mockImplementation(async (url: string) => url.includes("profiles/me") ? Response.json({ id, email: "user@example.test" }) : new Response("{}", { status: 403 })))
  window.history.pushState({}, "", `/institutions/${id}`)
  render(<ThemeProvider><App/></ThemeProvider>)
  expect(await screen.findByRole("alert")).toHaveProperty("textContent", "No tienes permiso para esta operación.")
  fireEvent.click(screen.getByRole("link", { name: "Configuración" }))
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
