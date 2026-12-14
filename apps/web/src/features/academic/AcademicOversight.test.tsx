import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { AcademicOversight } from "./AcademicOversight"

vi.mock("../auth/provider", () => ({ useAuth: () => ({ session: { user: { id: "regional" } } }) }))
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

function openOversight(path: string) {
  const base = "/organizations/:organizationId/academic-oversight"
  return render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Routes>
      <Route path={base} element={<AcademicOversight />} />
      <Route path={base + "/:personType/:profileId"} element={<AcademicOversight />} />
    </Routes></MemoryRouter>
  </QueryClientProvider>)
}

test("searches the authorized student directory and opens a center schedule in read-only mode", async () => {
  await i18n.changeLanguage("en")
  const org = "41bdeb3f-df0c-4b17-a16f-78ad1a81df34"
  const center = "fc873e9b-1694-f3f5-a074-6176d1556782"
  const id = "c2df1ad8-8e6b-48c3-a38c-000000000000"
  const fetchMock = vi.fn(async (url: string) => {
    const { pathname, searchParams } = new URL(url, "http://localhost")
    if (pathname.endsWith("/centers")) return Response.json([{ id: center, name: "Demo center" }])
    if (pathname.endsWith("/centers/" + center)) return Response.json({
      id: center, name: "Demo center", institution_type: "college", official_code: null,
      province: null, canton: null, district: null, map_coordinates: null, can_manage_catalog: false,
    })
    if (pathname.endsWith("/sections")) return Response.json([])
    if (pathname.endsWith("/classrooms")) return Response.json([{ id, name: "Mathematics", code: "10-1" }])
    if (pathname.endsWith("/schedule")) return Response.json({ rows: [], targets: [], blocks: [] })
    if (pathname.endsWith("/students/" + id)) return Response.json({
      id, name: "María Demo", center: "Demo center", institution_id: center,
      current_sections: ["10-1"],
      status: "active", created_at: "2026-11-27T00:00:00Z", classrooms: [],
      attendance: [], grades: [{ group_id: id, title: "Final exam", points: "8", max_points: "10" }],
    })
    expect(searchParams.get("search")).toBe("Mar")
    const offset = Number(searchParams.get("offset"))
    const limit = Number(searchParams.get("limit"))
    return Response.json(
      Array.from({ length: Math.min(limit, 61 - offset) }, (_, index) => {
        const position = offset + index
        return {
          id: id.slice(0, -12) + position.toString(16).padStart(12, "0"),
          name: position === 0 ? "María Demo" : `María Demo ${position + 1}`,
          center: "Demo center",
        }
      }),
      { headers: { "X-Total-Count": "61" } },
    )
  })
  vi.stubGlobal("fetch", fetchMock)
  const base = `/organizations/${org}/academic-oversight`
  const directory = openOversight(base)
  const centerLink = await screen.findByRole("link", { name: "Demo center" })
  expect(centerLink.getAttribute("target")).toBe("_blank")
  const centerPath = centerLink.getAttribute("href")!
  directory.unmount()
  openOversight(centerPath)
  fireEvent.click(await screen.findByRole("tab", { name: "Classrooms" }))
  expect(await screen.findByText("Mathematics · 10-1")).toBeTruthy()
  fireEvent.click(screen.getByRole("tab", { name: "Weekly schedule" }))
  expect(await screen.findByText("There are no scheduled classes yet.")).toBeTruthy()
  expect(screen.queryByRole("button", { name: "Edit shared timetable" })).toBeNull()
  expect(screen.queryByRole("tab", { name: "Subjects" })).toBeNull()
  fireEvent.click(screen.getByRole("link", { name: i18n.t("common:institutions") }))
  fireEvent.click(screen.getByRole("tab", { name: i18n.t("students:title") }))
  const search = screen.getByRole("searchbox", { name: "Search students by name" })
  const calls = fetchMock.mock.calls.length
  fireEvent.change(search, { target: { value: "M" } })
  expect(fetchMock).toHaveBeenCalledTimes(calls)
  fireEvent.change(search, { target: { value: "Mar" } })
  expect(await screen.findByText("Page 1 / 3")).toBeTruthy()
  fireEvent.click(screen.getByRole("button", { name: "Next" }))
  expect(await screen.findByText("Page 2 / 3")).toBeTruthy()
  expect(await screen.findByRole("link", { name: /María Demo 31/ })).toBeTruthy()
  fireEvent.click(screen.getByRole("button", { name: "Previous" }))
  const student = await screen.findByRole("link", { name: /^María Demo(?! \d)/ })
  const profile = student.getAttribute("href")!
  cleanup()
  openOversight(profile)
  expect(await screen.findByRole("heading", { name: "María Demo" })).toBeTruthy()
  fireEvent.click(screen.getByRole("tab", { name: i18n.t("common:oversightGrades") }))
  expect(await screen.findByText(/Final exam/)).toBeTruthy()
})

test("opens the employees subpage directly and loads the selected employee's profile", async () => {
  await i18n.changeLanguage("en")
  const org = "41bdeb3f-df0c-4b17-a16f-78ad1a81df34"
  const id = "c2df1ad8-8e6b-48c3-a38c-000000000000"
  const employee = { id, name: "Demo employee", email: "employee@example.test" }
  const fetchMock = vi.fn(async (url: string) => {
    if (url.endsWith("/staff/employees/" + id)) {
      return Response.json({
        ...employee,
        classrooms: [],
        history: [],
        roles: [{ institution_id: null, center: "MEP", role: "mep_central", status: "active" }],
      })
    }
    if (url.includes("/centers?")) return Response.json([{ id, name: "Demo center" }])
    expect(url).toContain("/teacher-accounts?")
    return Response.json([{
      id, profile_id: id, name: employee.name, login_email: employee.email, role: "director",
      activation_status: "activated", institution_id: id, institution_name: "Demo center",
    }])
  })
  vi.stubGlobal("fetch", fetchMock)
  const directory = openOversight(`/organizations/${org}/academic-oversight?section=employees`)
  const center = await screen.findByRole("option", { name: "Demo center" })
  fireEvent.change(screen.getByRole("combobox", { name: "Category" }), { target: { value: "director" } })
  fireEvent.change(screen.getByRole("combobox", { name: i18n.t("common:institution") }), { target: { value: center.getAttribute("value") } })
  const employeeLink = await screen.findByRole("link", { name: /Demo employee/ })
  await waitFor(() => expect(fetchMock.mock.calls.some(([url]) => url.includes("category=director") && url.includes("institution_id=" + id))).toBe(true))
  const profile = employeeLink.getAttribute("href")!
  directory.unmount()
  openOversight(profile)
  expect(await screen.findByRole("heading", { name: employee.name })).toBeTruthy()
  fireEvent.click(screen.getByRole("tab", { name: i18n.t("common:oversightStaffRoles") }))
  expect(await screen.findByText("Central authority · MEP")).toBeTruthy()
})
