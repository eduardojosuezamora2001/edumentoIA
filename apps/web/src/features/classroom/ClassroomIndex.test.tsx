import { cleanup, fireEvent, render, screen } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { ClassroomIndex } from "./ClassroomIndex"
import { AllClassroomsPage } from "./ClassroomDirectory"

vi.mock("../auth/provider", () => ({
  useAuth: () => ({ session: { user: { id: "authority" } } }),
}))

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test("combines institution filters and links each classroom to its own center", async () => {
  await i18n.changeLanguage("es-CR")
  const institutions = ["Norte", "Sur", "Caribe"].map((name, index) => ({
    id: `c2df1ad8-8e6b-48c3-a38c-${String(index).padStart(12, "0")}`, name, status: "active",
  }))
  const roomId = "fc873e9b-1694-f3f5-a074-6176d1556782"
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url.endsWith("/me/context")) return Response.json({ institutions, organizations: [] })
    const institution = institutions.find(item => url.endsWith("/" + item.id + "/classrooms"))
    return Response.json(institution ? [{ id: roomId, code: "9-1", subject_name: "Curso " + institution.name }] : [])
  }))
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><AllClassroomsPage /></MemoryRouter></QueryClientProvider>)
  const caribe = await screen.findByRole("link", { name: "Abrir aula: Curso Caribe" })
  expect(caribe.getAttribute("href")).toBe("/institutions/" + institutions[2].id + "/classrooms/" + roomId)
  fireEvent.click(screen.getByRole("button", { name: "Institución" }))
  fireEvent.click(await screen.findByRole("menuitemcheckbox", { name: "Norte" }))
  fireEvent.click(screen.getByRole("menuitemcheckbox", { name: "Sur" }))
  expect(screen.getByRole("link", { name: "Abrir aula: Curso Norte" })).toBeTruthy()
  expect(screen.getByRole("link", { name: "Abrir aula: Curso Sur" })).toBeTruthy()
  expect(screen.queryByRole("link", { name: "Abrir aula: Curso Caribe" })).toBeNull()
})

test("opens a single managed center directly, lists its classrooms and shows its schedule tab", async () => {
  await i18n.changeLanguage("en")
  const center = "fc873e9b-1694-f3f5-a074-6176d1556782"
  const room = "c2df1ad8-8e6b-48c3-a38c-000000000000"
  const fetchMock = vi.fn(async (url: string) => {
    if (url.endsWith("/me/context")) return Response.json({
      organizations: [], institutions: [{ id: center, name: "Demo school", status: "active" }],
    })
    if (url.endsWith("/academic/capabilities")) return Response.json({ manage: true, my_groups: false })
    return Response.json([{ id: room, code: "10-1", subject_name: "Mathematics" }])
  })
  vi.stubGlobal("fetch", fetchMock)
  render(<QueryClientProvider client={new QueryClient()}>
    <MemoryRouter initialEntries={["/classrooms"]}><Routes>
      <Route path="/classrooms" element={<AllClassroomsPage />} />
      <Route path="/institutions/:institutionId/classrooms" element={<ClassroomIndex />} />
    </Routes></MemoryRouter>
  </QueryClientProvider>)
  const classroom = await screen.findByRole("link", { name: /Mathematics/ })
  expect(classroom.getAttribute("href")).toBe(`/institutions/${center}/classrooms/${room}/insights?section=analytics`)
  expect(screen.getByRole("tab", { name: "Weekly schedule" })).toBeTruthy()
  expect(screen.queryByText("All institutions")).toBeNull()
})

test("filters classroom titles and codes and paginates the authorized results", async () => {
  await i18n.changeLanguage("es-CR")
  const classrooms = Array.from({ length: 11 }, (_, index) => ({
    id: `c2df1ad8-8e6b-48c3-a38c-${String(index).padStart(12, "0")}`,
    code: `9-${index + 1}`,
    subject_name: index === 10 ? "Matemáticas" : `Inglés ${index + 1}`,
  }))
  vi.stubGlobal("fetch", vi.fn(async (url: string) => Response.json(
    url.endsWith("/academic/capabilities") ? { manage: false, my_groups: false } : classrooms
  )))
  render(<QueryClientProvider client={new QueryClient()}>
    <MemoryRouter initialEntries={["/institutions/fc873e9b-1694-f3f5-a074-6176d1556782/classrooms"]}>
      <Routes><Route path="/institutions/:institutionId/classrooms" element={<ClassroomIndex />} /></Routes>
    </MemoryRouter>
  </QueryClientProvider>)
  await screen.findByRole("link", { name: "Abrir aula: Matemáticas" })
  expect(screen.queryByText("Todas las instituciones")).toBeNull()
  fireEvent.change(screen.getByLabelText("Filas por página"), { target: { value: "10" } })
  expect(screen.queryByRole("link", { name: "Abrir aula: Matemáticas" })).toBeNull()
  fireEvent.click(screen.getByRole("button", { name: "Siguiente" }))
  expect(screen.getByRole("link", { name: "Abrir aula: Matemáticas" })).toBeTruthy()
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "matematicas" } })
  expect(screen.getByRole("link", { name: "Abrir aula: Matemáticas" })).toBeTruthy()
  expect(screen.getAllByRole("status").some(status => status.textContent?.includes("Página 1 / 1"))).toBe(true)
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "9-2" } })
  expect(screen.getByRole("link", { name: "Abrir aula: Inglés 2" })).toBeTruthy()
})

test("explains why an organization authority has no virtual classrooms", async () => {
  await i18n.changeLanguage("es-CR")
  vi.stubGlobal("fetch", vi.fn().mockImplementation(async (url: string) =>
    url.endsWith("/academic/capabilities")
      ? new Response("{}", { status: 403 })
      : new Response("[]", { status: 200 }),
  ))
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={["/institutions/fc873e9b-1694-f3f5-a074-6176d1556782/classrooms"]}>
      <Routes><Route path="/institutions/:institutionId/classrooms" element={<ClassroomIndex />} /></Routes>
    </MemoryRouter>
  </QueryClientProvider>)
  expect(await screen.findByText(/Para probarlas, ingresa con una cuenta docente de prueba/)).toBeTruthy()
})
