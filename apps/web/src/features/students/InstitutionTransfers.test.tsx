import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { InstitutionTransfersPage } from "./InstitutionTransfers"

const institutionId = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
const studentId = "cff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const destinationId = "51f49883-45ad-4c32-81e0-f105c34af604"

vi.mock("../auth/provider", () => ({
  useAuth: () => ({ session: { user: { id: "manager" } } }),
}))

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test("reviews and confirms the student and destination before sending the transfer", async () => {
  await i18n.changeLanguage("es-CR")
  const destination = {
    id: destinationId, name: "Liceo de destino", institution_type: "college",
    official_code: "COL-01", jurisdiction: "San Carlos", map_coordinates: "10.32,-84.43",
  }
  let attempts = 0
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url.includes("/destinations")) return Response.json([destination])
    if (url.includes("/guardians/")) return Response.json([{ id: studentId, name: "Valeria Mora", relationship_type: "Madre" }])
    if (url.endsWith("/student-transfers") && init?.method === "POST") {
      attempts++
      if (attempts === 1) return Response.json({
        detail: [{ loc: ["body", "guardian_phone"], msg: "Invalid phone" }],
      }, { status: 422 })
      const now = "2026-12-01T12:00:00Z"
      return Response.json({
        id: studentId, student_name: "Ana Mora", source: { ...destination, id: institutionId },
        destination, section: null, status: "requested", created_at: now, expires_at: now,
        decided_at: null, decision_note: null, expired: false, completed_at: null,
      }, { status: 201 })
    }
    if (url.includes("/academic/levels")) return Response.json([{ id: institutionId, name: "Grado 7" }])
    if (url.includes("/students?")) return Response.json([{ id: studentId, display_name: "Ana Mora" }])
    if (url.endsWith("/transfer-record")) return Response.json({
      record_id: studentId, institution_id: institutionId, institution_name: "Colegio Central",
      student_name: "Ana Mora", enrollments: [], attendance: [], grades: [], conduct: [], activities: [],
    })
    return Response.json([])
  })
  vi.stubGlobal("fetch", fetchMock)
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[`/institutions/${institutionId}/students/transfers`]}>
      <Routes><Route path="/institutions/:institutionId/students/transfers" element={<InstitutionTransfersPage />} /></Routes>
    </MemoryRouter>
  </QueryClientProvider>)

  fireEvent.click(await screen.findByRole("tab", { name: "Nueva solicitud" }))
  const next = screen.getByRole<HTMLButtonElement>("button", { name: "Siguiente" })
  expect(next.disabled).toBe(true)
  fireEvent.click(screen.getByRole("button", { name: "Selecciona un estudiante" }))
  const dialog = within(await screen.findByRole("dialog"))
  await dialog.findByRole("option", { name: "Grado 7" })
  fireEvent.change(dialog.getByLabelText("Grado"), { target: { value: institutionId } })
  fireEvent.change(dialog.getByLabelText("Nombre del estudiante"), { target: { value: "Ana Mora" } })
  fireEvent.click(dialog.getByRole("button", { name: "Buscar" }))
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(
    expect.stringContaining(`status=active&search=Ana+Mora&limit=11&offset=0&level_id=${institutionId}`),
    expect.anything(),
  ))
  fireEvent.click(await dialog.findByRole("button", { name: "Ana Mora" }))
  expect(dialog.getByRole("tab", { name: "Perfil" }).getAttribute("aria-selected")).toBe("true")
  expect(await dialog.findByText("Colegio Central")).toBeTruthy()
  expect(next.disabled).toBe(true)
  fireEvent.click(dialog.getByRole("button", { name: "Confirmar estudiante" }))
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
  expect(screen.getByText("Ana Mora")).toBeTruthy()
  expect(next.disabled).toBe(false)
  fireEvent.click(next)
  fireEvent.click(screen.getByRole("button", { name: "Selecciona un centro" }))
  const centerDialog = within(await screen.findByRole("dialog"))
  fireEvent.change(centerDialog.getByRole("searchbox"), { target: { value: "COL-01" } })
  fireEvent.click(centerDialog.getByRole("button", { name: "Buscar" }))
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(
    expect.stringContaining("/destinations?search=COL-01"), expect.anything(),
  ))
  fireEvent.click(await centerDialog.findByRole("button", { name: /Liceo de destino/ }))
  expect(centerDialog.getByRole("tab", { name: "Datos del centro" }).getAttribute("aria-selected")).toBe("true")
  expect(centerDialog.getByRole("link").getAttribute("href")).toContain("10.32")
  fireEvent.click(centerDialog.getByRole("button", { name: "Confirmar centro" }))
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())

  fireEvent.change(screen.getByLabelText("Encargado legal"), { target: { value: studentId } })
  fireEvent.change(screen.getByLabelText(/Teléfono verificado/), { target: { value: "80000000" } })
  fireEvent.change(screen.getByLabelText(/Referencia de evidencia/), { target: { value: "ACTA-001" } })
  fireEvent.click(screen.getByRole("checkbox"))
  fireEvent.click(screen.getByRole("button", { name: "Enviar solicitud" }))
  expect((await screen.findByRole("alert")).textContent).toMatch(/teléfono válido/)
  expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/student-transfers"), expect.objectContaining({
    method: "POST",
    body: JSON.stringify({
      record_id: studentId, destination_id: destinationId, guardian_link_id: studentId,
      evidence_verified: true, evidence_ref: "ACTA-001", guardian_phone: "80000000",
    }),
  }))
  fireEvent.change(screen.getByLabelText(/Teléfono verificado/), { target: { value: "" } })
  fireEvent.click(screen.getByRole("button", { name: "Enviar solicitud" }))
  await waitFor(() => expect(attempts).toBe(2))
  expect(fetchMock.mock.calls.filter(([, init]) => init?.method === "POST").at(-1)?.[1]?.body)
    .toContain('"guardian_phone":null')
})
