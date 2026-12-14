import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { afterEach, beforeEach, expect, test, vi } from "vitest"

import i18n from "../../i18n/config"
import { StudentsPage } from "./StudentsPage"

const institutionId = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
const recordId = "cff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const groupId = "aff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const enrollmentId = "bff1ad8e-8e6b-48c3-a38c-6178e60daf75"

vi.mock("../auth/provider", () => ({
  useAuth: () => ({ session: { user: { id: "manager" } } }),
}))

afterEach(() => { cleanup(); vi.unstubAllGlobals() })
beforeEach(async () => { await i18n.changeLanguage("es-CR") })

test("search combines student name and grade in the institutional directory", async () => {
  const request = vi.fn(async (url: string) => {
    if (url.includes("/academic/levels")) return Response.json([{ id: groupId, name: "Séptimo" }])
    return Response.json([])
  })
  vi.stubGlobal("fetch", request)
  render(<QueryClientProvider client={new QueryClient()}>
    <MemoryRouter initialEntries={[`/institutions/${institutionId}/students/search`]}>
      <Routes><Route path="/institutions/:institutionId/students/search" element={<StudentsPage />} /></Routes>
    </MemoryRouter>
  </QueryClientProvider>)
  await screen.findByRole("option", { name: "Séptimo" })
  fireEvent.change(screen.getByLabelText("Grado"), { target: { value: groupId } })
  fireEvent.change(screen.getByLabelText("Nombre del estudiante"), { target: { value: "Sofia Mora" } })
  fireEvent.click(screen.getByRole("button", { name: "Buscar" }))
  await waitFor(() => expect(request).toHaveBeenCalledWith(
    expect.stringContaining(`/institutions/${institutionId}/students?search=Sofia%20Mora&level_id=${groupId}&limit=51&offset=0`),
    expect.anything(),
  ))
})

test("creates a conduct report from a student row and reads it from the profile", async () => {
  const student = { id: recordId, display_name: "Estudiante Demo", linked_user_id: null, status: "active" }
  let saved: Record<string, unknown> | undefined
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    let data: unknown = []
    if (url.endsWith("/conduct-reports") && init?.method === "POST") {
      saved = { ...JSON.parse(String(init.body)), id: enrollmentId, reference_points: 35 }
      data = saved
    } else if (url.includes("/conduct-reports?")) {
      data = saved ? [saved] : []
    } else if (url.endsWith(`/students/${recordId}`)) {
      data = student
    } else if (url.includes("/students?")) {
      data = [student]
    }
    return Response.json(data)
  })
  vi.stubGlobal("fetch", fetchMock)
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[`/institutions/${institutionId}/students`]}>
      <Routes><Route path="/institutions/:institutionId/students" element={<StudentsPage />} /></Routes>
    </MemoryRouter>
  </QueryClientProvider>)
  await screen.findByRole("rowheader", { name: "Estudiante Demo" })
  fireEvent.change(screen.getByLabelText("Filas por página"), { target: { value: "10" } })
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("limit=11&offset=0"), expect.anything()))
  await screen.findByRole("rowheader", { name: "Estudiante Demo" })
  fireEvent.click(screen.getByRole("button", { name: "Acciones de Estudiante Demo" }))
  fireEvent.click(await screen.findByRole("menuitem", { name: "Realizar boleta" }))
  fireEvent.change(await screen.findByLabelText("Categoría de falta"), { target: { value: "very_serious" } })
  expect(await screen.findByText("35 puntos")).toBeTruthy()
  fireEvent.change(screen.getByLabelText("Fecha y hora del incidente"), { target: { value: "2026-01-02T08:00" } })
  fireEvent.change(screen.getByLabelText("Descripción de los hechos"), { target: { value: "Incidente ficticio para revisar." } })
  fireEvent.click(screen.getByRole("button", { name: "Guardar boleta" }))
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
  const request = fetchMock.mock.calls.find(([, init]) => init?.method === "POST")
  expect(JSON.parse(String(request?.[1]?.body))).toEqual({
    category: "very_serious",
    occurred_at: new Date("2026-01-02T08:00").toISOString(),
    description: "Incidente ficticio para revisar.",
    proposed_action: null,
  })
  fireEvent.click(screen.getByRole("button", { name: "Acciones de Estudiante Demo" }))
  fireEvent.click(await screen.findByRole("menuitem", { name: "Ver perfil" }))
  expect(await screen.findByText("Incidente ficticio para revisar.")).toBeTruthy()
})

test("manager registers and enrolls a student in an active group", async () => {
  let created = false
  let enrolled = false
  let updated = false
  const fetchMock = vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET"
    let data: unknown = []
    if (url.endsWith("/me/profile")) data = {
      name: "Administración", has_avatar: false, email: null, identity_number: null,
      birth_date: null, platform_roles: [], is_student: false,
      scopes: [{ id: institutionId, name: "Institución", scope: "institution", status: "active", roles: ["administrator"] }],
    }
    else if (url.includes("academic/groups")) data = [{ id: groupId, institution_id: institutionId, code: "A", status: "active" }]
    else if (url.endsWith(`/students/${recordId}/history`)) data = { record_id: recordId, display_name: "Estudiante Demo", status: "active", enrollments: [] }
    else if (url.endsWith(`/students/${recordId}/revisions`)) data = []
    else if (url.endsWith(`/students/${recordId}`) && method === "PATCH") {
      updated = true
      data = { id: recordId, display_name: "Estudiante Actualizado", linked_user_id: null, status: "active" }
    } else if (url.endsWith(`/students/${recordId}`)) data = { id: recordId, display_name: updated ? "Estudiante Actualizado" : "Estudiante Demo", linked_user_id: null, status: "active" }
    else if (url.endsWith(`/students/${recordId}/guardians`)) data = []
    else if (url.endsWith("/students") && method === "POST") {
      created = true
      data = { id: recordId, display_name: "Estudiante Demo", linked_user_id: null, status: "active" }
    } else if (url.includes(`/students/${recordId}/enrollments`) && method === "POST") {
      enrolled = true
      data = { id: enrollmentId, record_id: recordId, group_id: groupId, status: "active", started_at: new Date().toISOString(), ended_at: null }
    } else if (url.includes(`/students/${recordId}/enrollments`)) {
      data = enrolled ? [{ id: enrollmentId, record_id: recordId, group_id: groupId, status: "active", started_at: new Date().toISOString(), ended_at: null }] : []
    } else if (url.includes("/students")) {
      data = created ? [{ id: recordId, display_name: "Estudiante Demo", linked_user_id: null, status: "active" }] : []
    }
    return new Response(JSON.stringify(data), { status: 200, headers: { "Content-Type": "application/json" } })
  })
  vi.stubGlobal("fetch", fetchMock)
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[`/institutions/${institutionId}/students`]}>
      <Routes><Route path="/institutions/:institutionId/students" element={<StudentsPage/>}/></Routes>
    </MemoryRouter>
  </QueryClientProvider>)
  fireEvent.click(screen.getByRole("button", { name: "Registrar estudiante" }))
  const dialog = await screen.findByRole("dialog")
  fireEvent.change(within(dialog).getByLabelText("Nombre del estudiante"), { target: { value: "Estudiante Demo" } })
  fireEvent.click(screen.getByRole("button", { name: "Registrar" }))
  await waitFor(() => expect(created).toBe(true))
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
  fireEvent.click(await screen.findByRole("tab", { name: "Matrículas" }))
  await screen.findByRole("option", { name: "A" })
  fireEvent.change(screen.getByLabelText("Grupo"), { target: { value: groupId } })
  fireEvent.click(screen.getByRole("button", { name: "Matricular" }))
  await waitFor(() => expect(enrolled).toBe(true))
  expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining(`/students/${recordId}/enrollments`), expect.objectContaining({ method: "POST" }))
  fireEvent.click(screen.getByRole("tab", { name: "Expediente" }))
  await screen.findByLabelText("Motivo del cambio")
  fireEvent.change(screen.getByLabelText("Nombre del estudiante"), { target: { value: "Estudiante Actualizado" } })
  fireEvent.change(screen.getByLabelText("Motivo del cambio"), { target: { value: "Corrección del nombre" } })
  fireEvent.click(screen.getByRole("button", { name: "Guardar cambios" }))
  await waitFor(() => expect(updated).toBe(true))
  expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining(`/students/${recordId}`), expect.objectContaining({ method: "PATCH", body: expect.stringContaining("Corrección del nombre") }))
  fireEvent.click(screen.getByRole("tab", { name: "Estudiantes" }))
  fireEvent.change(screen.getByLabelText("Filtrar por estado"), { target: { value: "inactive" } })
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("status=inactive"), expect.anything()))
})
