import { cleanup, fireEvent, render, screen } from "@testing-library/react"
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
    expect(searchParams.get("search")).toBe("Mar")
    return Response.json([{ id, name: "María Demo", center: "Demo center" }])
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
  expect(await screen.findByText("María Demo")).toBeTruthy()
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
    expect(url).toContain("/staff/employees?")
    return Response.json([employee])
  })
  vi.stubGlobal("fetch", fetchMock)
  render(<QueryClientProvider client={new QueryClient()}>
    <MemoryRouter initialEntries={[`/organizations/${org}/academic-oversight?section=employees`]}><Routes>
      <Route path="/organizations/:organizationId/academic-oversight" element={<AcademicOversight />} />
    </Routes></MemoryRouter>
  </QueryClientProvider>)
  const name = await screen.findByText(employee.name)
  expect(fetchMock).toHaveBeenCalledTimes(1)
  fireEvent.click(name)
  expect(await screen.findByText("Central authority · MEP")).toBeTruthy()
})
