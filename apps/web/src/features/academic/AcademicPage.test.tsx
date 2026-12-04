import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react"
import { afterEach, beforeEach, expect, test, vi } from "vitest"
import { ThemeProvider } from "../../components/theme-provider"
import { App } from "../../App"
import i18n from "../../i18n/config"

const id = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
vi.mock("../auth/provider", () => ({
  AuthProvider: ({ children }: { children: React.ReactNode }) => children,
  useAuth: () => ({
    session: {
      user: { id, email: "admin@example.test" },
    },
    loading: false,
  }),
}))

beforeEach(async () => {
  window.history.pushState({}, "", `/institutions/${id}/academic/campuses`)
  vi.stubGlobal("matchMedia", () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }))
  await i18n.changeLanguage("es-CR")
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

test("creates a campus through the real API client and refreshes the table", async () => {
  let campus: {
    id: string
    institution_id: string
    code: string
    name: string
    status: string
  } | null = null
  const fetchMock = vi
    .fn()
    .mockImplementation(async (url: string, init: RequestInit) => {
      if (url.includes("profiles/me"))
        return {
          ok: true,
          json: async () => ({ id, email: "admin@example.test" }),
        }
      if (init.method === "POST") {
        campus = {
          id,
          institution_id: id,
          code: "CENTRAL",
          name: "Sede Central",
          status: "active",
        }
        return { ok: true, json: async () => campus }
      }
      return { ok: true, json: async () => (campus ? [campus] : []) }
    })
  vi.stubGlobal("fetch", fetchMock)
  render(
    <ThemeProvider>
      <App />
    </ThemeProvider>
  )
  expect(await screen.findByRole("heading", { name: "Sedes" })).toBeTruthy()
  fireEvent.click(screen.getByRole("button", { name: /^Crear$/ }))
  await screen.findByRole("dialog")
  fireEvent.change(screen.getByRole("textbox", { name: "Código" }), {
    target: { value: "CENTRAL" },
  })
  fireEvent.change(screen.getByRole("textbox", { name: "Nombre" }), {
    target: { value: "Sede Central" },
  })
  fireEvent.click(screen.getByRole("button", { name: "Guardar" }))
  await waitFor(() =>
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining(`/institutions/${id}/academic/campuses`),
      expect.objectContaining({ method: "POST" })
    )
  )
  await waitFor(() =>
    expect(screen.getByRole("cell", { name: "Sede Central" })).toBeTruthy()
  )
  expect(fetchMock).toHaveBeenCalledWith(
    expect.stringContaining(`/institutions/${id}/academic/campuses`),
    expect.objectContaining({
      method: "POST",
      headers: expect.objectContaining({ "x-edumentor-request": "1" }),
    })
  )
})

test("shows authorization failure without exposing academic data", async () => {
  window.history.pushState(
    {},
    "",
    "/institutions/a6feae80-539b-4b5d-a540-7c9d31e4f7fa/academic/campuses"
  )
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockImplementation(async (url: string) =>
        url.includes("profiles/me")
          ? {
              ok: true,
              json: async () => ({ id, email: "admin@example.test" }),
            }
          : { ok: false, status: 403 }
      )
  )
  render(
    <ThemeProvider>
      <App />
    </ThemeProvider>
  )
  expect(await screen.findByRole("alert")).toHaveProperty(
    "textContent",
    "No tienes permiso para administrar esta institución."
  )
})

test("teacher sees only their assigned groups on the dedicated route", async () => {
  window.history.pushState({}, "", `/institutions/${id}/my-groups`)
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockImplementation(async (url: string) =>
        url.includes("profiles/me")
          ? {
              ok: true,
              json: async () => ({ id, email: "teacher@example.test" }),
            }
          : {
              ok: true,
              json: async () => [
                { id, institution_id: id, code: "G-1", capacity: 24 },
              ],
            }
      )
  )
  render(
    <ThemeProvider>
      <App />
    </ThemeProvider>
  )
  expect(await screen.findByRole("link", { name: "Abrir aula: G-1", exact: true })).toBeTruthy()
  expect(screen.queryByRole("link", { name: "Sedes" })).toBeNull()
})

test("deletes a campus only after confirmation and updates the table", async () => {
  const scopeId = "8e629da1-5b97-4d13-ae85-e5467c6906b5"
  let rows = [
    {
      id,
      institution_id: scopeId,
      code: "CENTRAL",
      name: "Sede Central",
      status: "active",
    },
  ]
  const fetchMock = vi
    .fn()
    .mockImplementation(async (url: string, init: RequestInit) => {
      if (url.includes("profiles/me"))
        return {
          ok: true,
          json: async () => ({ id, email: "admin@example.test" }),
        }
      if (init.method === "DELETE") {
        rows = []
        return { ok: true, status: 204 }
      }
      return { ok: true, json: async () => rows }
    })
  vi.stubGlobal("fetch", fetchMock)
  window.history.pushState({}, "", `/institutions/${scopeId}/academic/campuses`)
  render(
    <ThemeProvider>
      <App />
    </ThemeProvider>
  )
  expect(await screen.findByRole("cell", { name: "Sede Central" })).toBeTruthy()
  fireEvent.click(screen.getByRole("button", { name: "Eliminar" }))
  expect(await screen.findByRole("alertdialog")).toBeTruthy()
  expect(fetchMock).not.toHaveBeenCalledWith(expect.anything(), expect.objectContaining({ method: "DELETE" }))
  fireEvent.click(screen.getByRole("button", { name: /^Confirmar$/ }))
  await waitFor(() =>
    expect(screen.getAllByText("Registro eliminado.")[0]).toBeTruthy()
  )
  expect(fetchMock).toHaveBeenCalledWith(
    expect.stringContaining("/academic/campuses/"),
    expect.objectContaining({ method: "DELETE" })
  )
})
