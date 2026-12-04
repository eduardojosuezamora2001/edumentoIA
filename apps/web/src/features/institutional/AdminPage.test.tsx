import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter } from "react-router-dom"
import { afterEach, beforeEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { AdminPage } from "./AdminPage"

const requestId = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
vi.mock("../auth/provider", () => ({ useAuth: () => ({ session: { user: { id: "verifier" } } }) }))

function showPage() {
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><AdminPage /></MemoryRouter></QueryClientProvider>)
}

beforeEach(async () => { await i18n.changeLanguage("es-CR") })
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test("denies platform administration when the API rejects the verifier", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("{}", { status: 403 })))
  showPage()
  expect(await screen.findByRole("alert")).toHaveProperty("textContent", "No tienes permiso de verificación de plataforma.")
  expect(screen.queryByRole("button", { name: "Aprobar" })).toBeNull()
})

test("verifier can review a request without sending a client role", async () => {
  let approved = false
  const fetchMock = vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
    const data = url.endsWith("/admin/organizations") ? [] : url.endsWith("/organization-requests")
      ? approved ? [] : [{ id: requestId, status: "pending", proposed_name: "Centro piloto", organization_type: "OTHER", evidence_ref: "expediente externo", requester_id: requestId }]
      : { id: requestId, status: "active" }
    if (url.endsWith(`/organization-requests/${requestId}/approve`) && init?.method === "POST") approved = true
    return new Response(JSON.stringify(data), { status: 200, headers: { "Content-Type": "application/json" } })
  })
  vi.stubGlobal("fetch", fetchMock)
  showPage()
  expect(await screen.findByText("Centro piloto · OTHER")).toBeTruthy()
  fireEvent.click(screen.getByRole("button", { name: "Aprobar" }))
  await waitFor(() => expect(approved).toBe(true))
  expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining(`/organization-requests/${requestId}/approve`), expect.objectContaining({ method: "POST", headers: expect.objectContaining({ "x-edumentor-request": "1" }) }))
})

test("registered organization is shown without an inaccessible organization link", async () => {
  const organizationId = "77014626-6798-4ec8-ab81-101a54e92c1d"
  vi.stubGlobal("fetch", vi.fn().mockImplementation(async (url: string) => new Response(
    JSON.stringify(url.endsWith("/admin/organizations") || url.endsWith("/organization-requests") ? [] : { id: organizationId, status: "active" }),
    { status: 200, headers: { "Content-Type": "application/json" } },
  )))
  showPage()
  fireEvent.change(await screen.findByLabelText("Nombre"), { target: { value: "Organización piloto" } })
  fireEvent.change(screen.getByLabelText("Referencia de evidencia"), { target: { value: "DEMO-001" } })
  fireEvent.click(screen.getByRole("button", { name: "Crear" }))
  expect(await screen.findByText(organizationId)).toBeTruthy()
  expect(screen.queryByRole("link", { name: organizationId })).toBeNull()
  expect(screen.getByText(/asigna una autoridad verificada/)).toBeTruthy()
})

test.each(["OTHER", "MEP"])("verifier assigns an authority for organization type %s", async (kind) => {
  const organizationId = "77014626-6798-4ec8-ab81-101a54e92c1d"
  const authorityId = "afb7df1f-3950-4743-9013-63feb35ae507"
  const fetchMock = vi.fn().mockImplementation(async (url: string, init?: RequestInit) => new Response(JSON.stringify(
    url.endsWith("/admin/organizations") ? [{ id: organizationId, name: "Piloto", organization_type: kind, status: "active" }]
      : url.endsWith("/admin/profiles/lookup") ? { id: authorityId, email: "authority@example.test" }
      : url.endsWith("/organization-requests") || (url.endsWith("/territorial-grants") && !init?.method) ? [] : { id: authorityId, status: "active" },
  ), { status: 200, headers: { "Content-Type": "application/json" } }))
  vi.stubGlobal("fetch", fetchMock)
  showPage()
  fireEvent.change(await screen.findByLabelText("Organización"), { target: { value: organizationId } })
  fireEvent.change(screen.getByLabelText("Correo electrónico"), { target: { value: "authority@example.test" } })
  fireEvent.change(screen.getAllByLabelText("Referencia de evidencia")[0], { target: { value: "DEMO-001" } })
  const central = kind === "MEP"
  if (central) fireEvent.click(screen.getByLabelText("Conceder el perfil territorial de autoridad central del MEP"))
  fireEvent.click(screen.getByRole("button", { name: "Asignar autoridad" }))
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/admin/profiles/lookup"), expect.objectContaining({ method: "POST", body: JSON.stringify({ email: "authority@example.test" }) })))
  const path = central ? "territorial-grants" : "authorities"
  const body = central ? { user_id: authorityId, profile: "mep_central", evidence_ref: "DEMO-001" } : { user_id: authorityId, evidence_ref: "DEMO-001" }
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining(`/organizations/${organizationId}/${path}`), expect.objectContaining({ method: "POST", body: JSON.stringify(body) })))
})
