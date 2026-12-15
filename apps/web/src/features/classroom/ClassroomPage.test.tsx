import { cleanup, fireEvent, render, screen } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { ClassroomPage } from "./ClassroomPage"
import { StudentCourse } from "./StudentCourse"

vi.mock("../auth/provider", () => ({
  useAuth: () => ({ session: { user: { id: "teacher" } } }),
}))

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test("student can expand named and unnamed course sessions", async () => {
  await i18n.changeLanguage("es-CR")
  vi.stubGlobal("fetch", vi.fn(async () => Response.json([
    { id: "fc873e9b-1694-f3f5-a074-6176d1556782", occurs_on: "2026-12-10", label: "Primera clase" },
    { id: "a9b8f9b8-93d8-4ab2-9d26-b902e6dfec2d", occurs_on: "2026-12-09", label: "" },
  ])))
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudentCourse endpoint="/classrooms/course/sessions" token="student" activities={[]}
        pending={false} error={false} renderActivity={() => null} pagination={null} />
    </QueryClientProvider>
  )
  const named = await screen.findByRole("button", { name: /Primera clase/ })
  const unnamed = screen.getByRole("button", { name: /Clase del/ })
  expect(named.getAttribute("aria-expanded")).toBe("false")
  fireEvent.click(named)
  expect(named.getAttribute("aria-expanded")).toBe("true")
  fireEvent.click(screen.getByRole("button", { name: "Expandir todo" }))
  expect(unnamed.getAttribute("aria-expanded")).toBe("true")
  fireEvent.click(screen.getByRole("button", { name: "Colapsar todo" }))
  expect(named.getAttribute("aria-expanded")).toBe("false")
  expect(screen.getByRole("button", { name: "General" }).getAttribute("aria-expanded")).toBe("false")
})

test("teacher can see students enrolled in the current virtual classroom", async () => {
  await i18n.changeLanguage("es-CR")
  const fetchMock = vi.fn().mockImplementation(async (url: string) => {
    const result = url.endsWith("/access")
      ? { teacher: true, ai_available: false, storage_available: false }
      : url.endsWith("/roster")
        ? Array.from({ length: 11 }, (_, index) => ({
          enrollment_id: `c2df1ad8-8e6b-48c3-a38c-${String(index).padStart(12, "0")}`,
          record_id: "fc873e9b-1694-f3f5-a074-6176d1556782",
          display_name: index === 10 ? "Sofía Demo" : `Estudiante DEMO 1-1-${String(index + 1).padStart(2, "0")}`,
        }))
        : []
    return new Response(JSON.stringify(result), { status: 200, headers: { "Content-Type": "application/json" } })
  })
  vi.stubGlobal("fetch", fetchMock)
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={["/institutions/fc873e9b-1694-f3f5-a074-6176d1556782/classrooms/0685049a-a7d1-e99c-f29b-64e2be327637"]}>
      <Routes><Route path="/institutions/:institutionId/classrooms/:groupId" element={<ClassroomPage />} /></Routes>
    </MemoryRouter>
  </QueryClientProvider>)
  fireEvent.click(await screen.findByRole("tab", { name: "Estudiantes" }))
  expect(await screen.findByText("Estudiante DEMO 1-1-01")).toBeTruthy()
  fireEvent.change(screen.getByLabelText("Filas por página"), { target: { value: "10" } })
  expect(screen.queryByText("Sofía Demo")).toBeNull()
  fireEvent.click(screen.getByRole("button", { name: "Siguiente" }))
  expect(screen.getByText("Sofía Demo")).toBeTruthy()
  fireEvent.change(screen.getByRole("searchbox", { name: "Buscar por nombre" }), { target: { value: "sofia" } })
  expect(screen.getByText("Sofía Demo")).toBeTruthy()
  expect(screen.getByText("Página 1")).toBeTruthy()
  expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/groups/0685049a-a7d1-e99c-f29b-64e2be327637/roster"), expect.objectContaining({ headers: expect.objectContaining({ "x-edumentor-request": "1" }) }))
})

test.each([false, true])("shows the classroom plan with official publication = %s", async (official) => {
  await i18n.changeLanguage("es-CR")
  const institution = "fc873e9b-1694-f3f5-a074-6176d1556782"
  const group = "0685049a-a7d1-e99c-f29b-64e2be327637"
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const data = url.endsWith("/access")
      ? { teacher: true, code: "9-3", subject_name: "Matemáticas" }
      : url.endsWith("/reference")
        ? {
            provisioned: true,
            catalog_item: null,
            reference: { version_id: group, title: "Matemáticas de noveno", number: 2 },
            regulation: official ? {
              id: group, title: "Programa oficial de noveno", number: 3, level_position: 9,
              evidence_ref: "Referencia 123", published_at: "2026-11-24T00:00:00Z", index_status: "ready",
            } : null,
          }
        : []
    return Response.json(data)
  }))
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[`/institutions/${institution}/classrooms/${group}`]}>
        <Routes><Route path="/institutions/:institutionId/classrooms/:groupId" element={<ClassroomPage />} /></Routes>
      </MemoryRouter>
    </QueryClientProvider>
  )
  expect(await screen.findByRole("heading", { name: "Matemáticas · 9-3" })).toBeTruthy()
  fireEvent.click(screen.getByRole("tab", { name: i18n.t("curriculum:mepPlanning") }))
  expect(await screen.findByText(official ? "Programa oficial de noveno · v3" : "Todavía no hay un planeamiento publicado.")).toBeTruthy()
  if (official) {
    expect(screen.getByText("Referencia de la fuente oficial")).toBeTruthy()
    expect(screen.queryByText("Matemáticas de noveno · v2")).toBeNull()
  }
})
