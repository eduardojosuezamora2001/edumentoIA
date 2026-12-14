import { cleanup, fireEvent, render, screen } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter, Routes, Route } from "react-router-dom"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { CreateClassroomPage } from "./CreateClassroomPage"

vi.mock("../auth/provider", () => ({
  useAuth: () => ({ session: { user: { id: "administrator" } } }),
}))
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

const id = "fc873e9b-1694-f3f5-a074-6176d1556782"

function showWizard() {
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/institutions/" + id + "/classrooms/new"]}>
    <Routes>
      <Route path="/institutions/:institutionId/classrooms/new" element={<CreateClassroomPage />} />
      <Route path="/" element={<h1>Inicio</h1>} />
    </Routes>
  </MemoryRouter></QueryClientProvider>)
}

test("authorized administrator creates a course and enrolls selected students after choosing teachers", async () => {
  await i18n.changeLanguage("es-CR")
  const sends: { path: string; body: object }[] = []
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const { pathname } = new URL(url, "http://localhost")
    if (init?.method === "POST") {
      sends.push({ path: pathname, body: JSON.parse(String(init.body)) })
      return Response.json({ id, group_id: id, assignment_id: id, version_id: null })
    }
    if (pathname.endsWith("/capabilities")) return Response.json({ manage: true, my_groups: false })
    if (pathname.endsWith("/teaching-options")) return Response.json([{ id, label: "Matemáticas", program_id: id, level_id: null }])
    if (pathname.endsWith("/teachers")) return Response.json([{ id, label: "Laura Méndez" }])
    if (pathname.endsWith("/campuses")) return Response.json([{ id, code: "A", status: "active" }])
    if (pathname.endsWith("/periods")) return Response.json([{ id, name: "2026", status: "active", program_id: id }])
    if (pathname.endsWith("/programs")) return Response.json([{ id, name: "Talleres", status: "active", organization_mode: "course_based", allow_direct_enrollment: true }])
    if (pathname.endsWith("/students")) return Response.json([{ id, display_name: "Sofía Vargas" }])
    return Response.json([])
  }))
  showWizard()
  fireEvent.change(await screen.findByLabelText(i18n.t("academic:subjects")), { target: { value: id } })
  fireEvent.change(screen.getByLabelText(i18n.t("academic:campuses")), { target: { value: id } })
  fireEvent.change(screen.getByLabelText(i18n.t("academic:periods")), { target: { value: id } })
  fireEvent.change(screen.getByLabelText("Código"), { target: { value: "TALLER-1" } })
  fireEvent.click(screen.getByRole("button", { name: "Siguiente" }))
  fireEvent.click(await screen.findByRole("checkbox", { name: "Sofía Vargas" }))
  fireEvent.click(screen.getByRole("button", { name: "Continuar a docentes" }))
  fireEvent.click(screen.getByRole("checkbox", { name: "Laura Méndez" }))
  expect(sends).toHaveLength(0)
  fireEvent.click(screen.getByRole("button", { name: "Crear aula" }))
  expect(await screen.findByText(/Aula y asignaciones guardadas/)).toBeTruthy()
  expect(sends).toEqual([
    { path: "/api/v1/institutions/" + id + "/academic-catalog/classrooms", body: { program_subject_id: id, campus_id: id, capacity: 40, membership_id: id, period_id: id, code: "TALLER-1" } },
    { path: "/api/v1/institutions/" + id + "/students/" + id + "/enrollments", body: { group_id: id } },
  ])
})

test("accounts without academic management cannot start setup", async () => {
  await i18n.changeLanguage("es-CR")
  const fetchMock = vi.fn(async () => Response.json({ manage: false, my_groups: true }))
  vi.stubGlobal("fetch", fetchMock)
  showWizard()
  expect(await screen.findByRole("heading", { name: "Inicio" })).toBeTruthy()
  expect(screen.queryByRole("tab")).toBeNull()
  expect(fetchMock).toHaveBeenCalledTimes(1)
})
