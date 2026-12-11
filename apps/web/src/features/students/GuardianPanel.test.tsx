import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { afterEach, beforeEach, expect, test, vi } from "vitest"

import i18n from "../../i18n/config"
import { GuardianPanel } from "./GuardianPanel"

const institutionId = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
const recordId = "cff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const guardianId = "aff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const linkId = "bff1ad8e-8e6b-48c3-a38c-6178e60daf75"

afterEach(() => { cleanup(); vi.unstubAllGlobals() })
beforeEach(async () => { await i18n.changeLanguage("es-CR") })

test("administrator grants only selected access and can revoke it", async () => {
  let created = false
  let revoked = false
  const fetchMock = vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET"
    const link = { id: linkId, record_id: recordId, guardian_user_id: guardianId, relationship_type: "Encargado legal", can_view_attendance: true, can_view_grades: false, status: revoked ? "revoked" : "active", verified_at: new Date().toISOString(), revoked_at: revoked ? new Date().toISOString() : null }
    let data: unknown = []
    if (url.endsWith(`/students/${recordId}/guardians`) && method === "POST") { created = true; data = link }
    else if (url.endsWith(`/students/${recordId}/guardians`)) data = created ? [link] : []
    else if (url.endsWith(`/guardian-links/${linkId}/revoke`) && method === "POST") { revoked = true; data = { ...link, status: "revoked", revoked_at: new Date().toISOString() } }
    return new Response(JSON.stringify(data), { status: 200, headers: { "Content-Type": "application/json" } })
  })
  vi.stubGlobal("fetch", fetchMock)
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <GuardianPanel institutionId={institutionId} recordId={recordId} token="test-token" editable/>
  </QueryClientProvider>)
  fireEvent.change(screen.getByLabelText("ID de cuenta del encargado"), { target: { value: guardianId } })
  fireEvent.change(screen.getByLabelText("Tipo de relación"), { target: { value: "Encargado legal" } })
  fireEvent.change(screen.getByLabelText("Referencia de evidencia verificada"), { target: { value: "Expediente 123" } })
  fireEvent.click(screen.getByLabelText("Permitir consultar asistencia"))
  fireEvent.click(screen.getByRole("button", { name: "Vincular encargado" }))
  await waitFor(() => expect(created).toBe(true))
  const request = fetchMock.mock.calls.find(([url, init]) => String(url).endsWith(`/students/${recordId}/guardians`) && (init as RequestInit)?.method === "POST")
  expect(JSON.parse(String((request?.[1] as RequestInit).body))).toMatchObject({ can_view_attendance: true, can_view_grades: false })
  fireEvent.click(await screen.findByRole("button", { name: "Revocar acceso" }))
  await waitFor(() => expect(revoked).toBe(true))
})
