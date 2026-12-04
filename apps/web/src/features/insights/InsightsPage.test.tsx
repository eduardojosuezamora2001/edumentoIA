import { cleanup, fireEvent, render, screen } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { InsightsPage } from "./InsightsPage"

const institution = "fc873e9b-1694-f3f5-a074-6176d1556782"
const group = "0685049a-a7d1-e99c-f29b-64e2be327637"

vi.mock("../auth/provider", () => ({
  useAuth: () => ({ session: { user: { id: "teacher" } } }),
}))

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test("authorized group analytics uses API metrics and locale labels", async () => {
  await i18n.changeLanguage("es-CR")
  const fetchMock = vi.fn().mockImplementation(async (url: string) => {
    const body = url.includes("/analytics/groups/") ? {
      group_id: group, subject_id: institution, period_id: institution,
      enrolled: 15, assessments: 2, students_with_attempts: 12,
      completed_attempts: 11, released_results: 10,
      average_released_percent: 72.5,
      result_distribution: { "0-24": 1, "25-49": 2, "50-74": 3, "75-100": 4 },
      activities_published: 3, submissions: 8, delivery_rate_percent: 53.33,
      attendance: { present: 13, absent: 2 }, monthly_released_average: [],
    } : []
    return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } })
  })
  vi.stubGlobal("fetch", fetchMock)
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[`/institutions/${institution}/classrooms/${group}/insights`]}>
      <Routes><Route path="/institutions/:institutionId/classrooms/:groupId/insights" element={<InsightsPage />} /></Routes>
    </MemoryRouter>
  </QueryClientProvider>)
  expect(screen.getByRole("navigation", { name: "Secciones de supervisión" })).toBeTruthy()
  fireEvent.click(screen.getByRole("button", { name: "Analítica" }))
  expect(await screen.findByText("72.5%", { exact: true })).toBeTruthy()
  expect(screen.getByText("Estudiantes inscritos")).toBeTruthy()
  expect(fetchMock).toHaveBeenCalledWith(
    expect.stringContaining(`/analytics/groups/${group}`),
    expect.objectContaining({ headers: expect.objectContaining({ "x-edumentor-request": "1" }) }),
  )
  await i18n.changeLanguage("en")
  expect(await screen.findByText("Enrolled students")).toBeTruthy()
})

test("administrator analytics deep link opens without requesting classroom activities", async () => {
  await i18n.changeLanguage("es-CR")
  const fetchMock = vi.fn().mockImplementation(async (url: string) => {
    if (!url.includes("/analytics/groups/")) throw new Error("Unexpected endpoint")
    return new Response(JSON.stringify({
      group_id: group, subject_id: institution, period_id: institution,
      enrolled: 0, assessments: 0, students_with_attempts: 0,
      completed_attempts: 0, released_results: 0,
      average_released_percent: null,
      result_distribution: { "0-24": 0, "25-49": 0, "50-74": 0, "75-100": 0 },
      activities_published: 0, submissions: 0, delivery_rate_percent: null,
      attendance: {}, monthly_released_average: [],
    }), { status: 200, headers: { "Content-Type": "application/json" } })
  })
  vi.stubGlobal("fetch", fetchMock)
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[`/institutions/${institution}/classrooms/${group}/insights?section=analytics`]}>
      <Routes><Route path="/institutions/:institutionId/classrooms/:groupId/insights" element={<InsightsPage />} /></Routes>
    </MemoryRouter>
  </QueryClientProvider>)
  expect(await screen.findByRole("heading", { name: "Resultados del grupo" })).toBeTruthy()
  expect(fetchMock).toHaveBeenCalledTimes(1)
})
