import { cleanup, fireEvent, render, screen, within } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { AcademicOversight } from "./AcademicOversight"

vi.mock("../auth/provider", () => ({ useAuth: () => ({ session: { user: { id: "regional" } } }) }))
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test("searches the authorized student directory and opens a center schedule in read-only mode", async () => {
  await i18n.changeLanguage("en")
  const org = "41bdeb3f-df0c-4b17-a16f-78ad1a81df34"
  const center = "fc873e9b-1694-f3f5-a074-6176d1556782"
  const id = "c2df1ad8-8e6b-48c3-a38c-000000000000"
  const fetchMock = vi.fn(async (url: string) => {
    const { pathname, searchParams } = new URL(url, "http://localhost")
    if (pathname.endsWith("/centers")) return Response.json([{ id: center, name: "Demo center" }])
    if (pathname.endsWith("/classrooms")) return Response.json([{ id, name: "Mathematics", code: "10-1" }])
    if (pathname.endsWith("/schedule")) return Response.json({ rows: [], targets: [], blocks: [] })
    if (pathname.endsWith("/students/" + id)) return Response.json({
      id, name: "María Demo", center: "Demo center", institution_id: center,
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
  render(<QueryClientProvider client={new QueryClient()}>
    <MemoryRouter initialEntries={[`/organizations/${org}/academic-oversight`]}><Routes>
      <Route path="/organizations/:organizationId/academic-oversight" element={<AcademicOversight />} />
    </Routes></MemoryRouter>
  </QueryClientProvider>)
  fireEvent.click(await screen.findByRole("button", { name: "Demo center" }))
  expect(await screen.findByText("Mathematics · 10-1")).toBeTruthy()
  fireEvent.click(screen.getByRole("tab", { name: "Weekly schedule" }))
  expect(await screen.findByText("There are no scheduled classes yet.")).toBeTruthy()
  expect(screen.queryByRole("button", { name: "Edit shared timetable" })).toBeNull()
  fireEvent.click(screen.getByRole("tab", { name: i18n.t("students:title") }))
  const search = screen.getByRole("searchbox", { name: "Search students by name" })
  const calls = fetchMock.mock.calls.length
  fireEvent.change(search, { target: { value: "M" } })
  expect(fetchMock).toHaveBeenCalledTimes(calls)
  fireEvent.change(search, { target: { value: "Mar" } })
  expect(await screen.findByText("Page 1 / 3")).toBeTruthy()
  fireEvent.click(screen.getByRole("button", { name: "Next" }))
  expect(await screen.findByText("Page 2 / 3")).toBeTruthy()
  expect(await screen.findByRole("button", { name: /María Demo 31/ })).toBeTruthy()
  fireEvent.click(screen.getByRole("button", { name: "Previous" }))
  fireEvent.click(await screen.findByText("María Demo", { exact: true }))
  const profile = within(await screen.findByRole("dialog", { name: "María Demo" }))
  expect(await profile.findByRole("tab", { name: i18n.t("common:overview"), selected: true })).toBeTruthy()
  fireEvent.click(profile.getByRole("tab", { name: i18n.t("common:oversightGrades") }))
  expect(await profile.findByText(/Final exam/)).toBeTruthy()
  expect(profile.queryByRole("link", { name: "Demo center" })).toBeNull()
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
        roles: [{ institution_id: null, center: "MEP", role: "mep_central", status: "active" }],
      })
    }
    if (url.includes("/centers?")) return Response.json([{ id, name: "Demo center" }])
    expect(url).toContain("/staff/employees?")
    return Response.json([employee])
  })
  vi.stubGlobal("fetch", fetchMock)
  render(<QueryClientProvider client={new QueryClient()}>
    <MemoryRouter initialEntries={[`/organizations/${org}/academic-oversight?section=employees`]}><Routes>
      <Route path="/organizations/:organizationId/academic-oversight" element={<AcademicOversight />} />
    </Routes></MemoryRouter>
  </QueryClientProvider>)
  const center = await screen.findByRole("option", { name: "Demo center" })
  fireEvent.change(screen.getByRole("combobox", { name: "Category" }), { target: { value: "director" } })
  fireEvent.change(screen.getByRole("combobox", { name: i18n.t("common:institution") }), { target: { value: center.getAttribute("value") } })
  await screen.findByRole("button", { name: /Demo employee/ })
  expect(fetchMock.mock.calls.some(([url]) => url.includes("category=director") && url.includes("institution_id=" + id))).toBe(true)
  fireEvent.click(screen.getByRole("button", { name: /Demo employee/ }))
  const profile = within(await screen.findByRole("dialog", { name: employee.name }))
  expect(await profile.findByRole("tabpanel", { name: i18n.t("common:overview") })).toBeTruthy()
  fireEvent.click(profile.getByRole("tab", { name: "Roles" }))
  expect(await profile.findByText("Central authority · MEP")).toBeTruthy()
})
