import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { afterEach, beforeEach, expect, test, vi } from "vitest"

import i18n from "../../i18n/config"
import { AttendancePage } from "./AttendancePage"

const institutionId = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
const groupId = "aff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const sessionId = "dff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const enrollmentId = "bff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const recordId = "cff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const entryId = "eff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const secondEnrollment = "bff1ad8e-8e6b-48c3-a38c-6178e60daf76"
const secondEntry = "eff1ad8e-8e6b-48c3-a38c-6178e60daf76"

vi.mock("../auth/provider", () => ({
  useAuth: () => ({ session: { user: { id: "teacher" } } }),
}))

afterEach(() => { cleanup(); vi.unstubAllGlobals() })
beforeEach(async () => { await i18n.changeLanguage("es-CR") })

test("teacher creates a session and records attendance for an enrolled student", async () => {
  let sessionCreated = false
  const saved: object[] = []
  const reason = "Transporte"
  const fetchMock = vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET"
    let data: unknown = []
    if (url.includes("academic/capabilities")) data = { manage: false, my_groups: true }
    else if (url.includes(`/groups/${groupId}/roster`)) data = [
      { enrollment_id: enrollmentId, record_id: recordId, display_name: "Ana Demo" },
      { enrollment_id: secondEnrollment, record_id: secondEnrollment, display_name: "Sofía Demo" },
    ]
    else if (url.endsWith(`/groups/${groupId}/attendance/summary`)) data = { group_id: groupId, sessions: sessionCreated ? 1 : 0, present: saved.length > 1 ? 1 : 0, absent: 0, late: saved.length ? 1 : 0, justified: 0 }
    else if (url.endsWith(`/groups/${groupId}/sessions`) && method === "POST") {
      sessionCreated = true
      data = { id: sessionId, group_id: groupId, occurs_on: "2026-11-16", label: "Lección 1", created_at: new Date().toISOString() }
    } else if (url.endsWith(`/groups/${groupId}/sessions`)) data = sessionCreated ? [{ id: sessionId, group_id: groupId, occurs_on: "2026-11-16", label: "Lección 1", created_at: new Date().toISOString() }] : []
    else if (url.endsWith(`/sessions/${sessionId}/attendance`) && method === "POST") {
      const payload = JSON.parse(String(init?.body))
      data = { ...payload, id: payload.enrollment_id === enrollmentId ? entryId : secondEntry, session_id: sessionId, recorded_at: new Date().toISOString() }
      saved.push(data as object)
    } else if (url.endsWith(`/attendance/${entryId}`) && method === "PATCH") {
      data = { ...saved[0], ...JSON.parse(String(init?.body)) }
      saved[0] = data as object
    } else if (url.endsWith(`/sessions/${sessionId}/attendance`)) data = saved
    else if (url.includes("/revisions")) data = []
    return new Response(JSON.stringify(data), { status: 200, headers: { "Content-Type": "application/json" } })
  })
  vi.stubGlobal("fetch", fetchMock)
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[`/institutions/${institutionId}/classrooms/${groupId}/attendance`]}>
      <Routes><Route path="/institutions/:institutionId/classrooms/:groupId/attendance" element={<AttendancePage/>}/></Routes>
    </MemoryRouter>
  </QueryClientProvider>)

  expect(await screen.findByText("Ana Demo")).toBeTruthy()
  expect(within(screen.getByRole("row", { name: /Ana Demo/ })).getByRole("button", { name: "Tardía" }).hasAttribute("disabled")).toBe(true)

  expect(screen.queryByLabelText("Fecha")).toBeNull()
  expect(screen.getByLabelText("Nombre de la sesión (opcional)").hasAttribute("required")).toBe(false)
  fireEvent.click(screen.getByRole("button", { name: "Crear sesión" }))
  await waitFor(() => expect(sessionCreated).toBe(true))
  expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining(`/groups/${groupId}/sessions`), expect.objectContaining({ method: "POST", body: JSON.stringify({ label: "" }) }))
  expect(await screen.findByText("Ana Demo")).toBeTruthy()
  const student = screen.getByRole("row", { name: /Ana Demo/ })
  fireEvent.click(within(student).getByRole("button", { name: "Tardía" }))
  fireEvent.change(screen.getByLabelText("Motivo de la tardía"), { target: { value: reason } })
  fireEvent.click(screen.getByRole("button", { name: "Registrar" }))
  expect(saved).toHaveLength(0)
  fireEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Confirmar" }))
  await waitFor(() => expect(saved).toHaveLength(1))
  expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining(`/sessions/${sessionId}/attendance`), expect.objectContaining({ method: "POST", body: JSON.stringify({ enrollment_id: enrollmentId, status: "late", observation: reason }) }))
  const markPresent = screen.getByRole("button", { name: "Marcar pendientes como presentes" })
  await waitFor(() => expect(markPresent.hasAttribute("disabled")).toBe(false))
  fireEvent.click(markPresent)
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "ana" } })
  expect(screen.queryByRole("row", { name: /Sofía Demo/ })).toBeNull()
  fireEvent.click(screen.getByRole("button", { name: "Registrar" }))
  fireEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Confirmar" }))
  await waitFor(() => expect(saved).toHaveLength(2))
  expect(saved).toEqual([
    expect.objectContaining({ enrollment_id: enrollmentId, status: "late", observation: reason }),
    expect.objectContaining({ enrollment_id: secondEnrollment, status: "present", observation: "" }),
  ])
  const present = within(screen.getByRole("row", { name: /Ana Demo/ })).getByRole("button", { name: "Presente" })
  await waitFor(() => expect(present.hasAttribute("disabled")).toBe(false))
  fireEvent.click(present)
  const correct = screen.getByRole("button", { name: "Corregir" })
  expect(correct.hasAttribute("disabled")).toBe(true)
  fireEvent.change(screen.getByLabelText(/motivo de la corrección/i), { target: { value: "Registro verificado" } })
  fireEvent.click(correct)
  expect(saved[0]).toMatchObject({ status: "late" })
  fireEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "Confirmar" }))
  await waitFor(() => expect(saved[0]).toMatchObject({ status: "present", reason: "Registro verificado" }))
  await waitFor(() => expect(screen.getByRole("row", { name: /Ana Demo/ }).hasAttribute("data-dirty")).toBe(false))
})
