import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { afterEach, beforeEach, expect, test, vi } from "vitest"

import i18n from "../../i18n/config"
import { GradebookPage } from "./GradebookPage"

const institutionId = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
const groupId = "aff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const offeringId = "bff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const schemeId = "cff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const categoryId = "dff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const itemId = "eff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const activityId = "aff2ad8e-8e6b-48c3-a38c-6178e60daf75"
const enrollmentId = "bff2ad8e-8e6b-48c3-a38c-6178e60daf75"
const recordId = "cff2ad8e-8e6b-48c3-a38c-6178e60daf75"
const gradeId = "dff2ad8e-8e6b-48c3-a38c-6178e60daf75"

vi.mock("../auth/provider", () => ({
  useAuth: () => ({ session: { user: { id: "teacher" } } }),
}))

afterEach(() => { cleanup(); vi.unstubAllGlobals() })
beforeEach(async () => { await i18n.changeLanguage("es-CR") })

test("teacher records a formal grade for an enrolled student", async () => {
  let recorded = false
  const fetchMock = vi.fn().mockImplementation(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET"
    let data: unknown = []
    if (url.includes("academic/capabilities")) data = { manage: false, my_groups: true }
    else if (url.endsWith(`/groups/${groupId}/academic-report`)) data = { group_id: groupId, period_id: offeringId, active_enrollments: 1, attendance: { present: 0, absent: 0, late: 0, justified: 0 }, grade_items: 1, published_grades: 0, complete_enrollments: 0, closed: false }
    else if (url.endsWith(`/groups/${groupId}/gradebook-config`)) data = { scheme: { id: schemeId, offering_id: offeringId, name: "Local", status: "active" }, categories: [{ id: categoryId, scheme_id: schemeId, name: "Pruebas", weight: "100.00" }] }
    else if (url.endsWith(`/groups/${groupId}/grade-items`)) data = [{ id: itemId, group_id: groupId, activity_id: activityId, category_id: categoryId, max_points: "10.00" }]
    else if (url.endsWith(`/groups/${groupId}/roster`)) data = [{ enrollment_id: enrollmentId, record_id: recordId, display_name: "Ana Demo" }]
    else if (url.endsWith(`/grade-items/${itemId}/grades`) && method === "POST") { recorded = true; data = { id: gradeId, item_id: itemId, enrollment_id: enrollmentId, points: "8.00", status: "draft", source: "manual", source_attempt_id: null, comment: "" } }
    else if (url.endsWith(`/groups/${groupId}/grades?item_id=${itemId}`)) data = recorded ? [{ id: gradeId, item_id: itemId, enrollment_id: enrollmentId, points: "8.00", status: "draft", source: "manual", source_attempt_id: null, comment: "" }] : []
    else if (url.includes("/rectifications") || url.includes("/revisions")) data = []
    return new Response(JSON.stringify(data), { status: 200, headers: { "Content-Type": "application/json" } })
  })
  vi.stubGlobal("fetch", fetchMock)
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[`/institutions/${institutionId}/classrooms/${groupId}/grades`]}>
      <Routes><Route path="/institutions/:institutionId/classrooms/:groupId/grades" element={<GradebookPage/>}/></Routes>
    </MemoryRouter>
  </QueryClientProvider>)
  fireEvent.click(await screen.findByRole("button", { name: "Abrir notas" }))
  expect((await screen.findAllByText("Ana Demo")).length).toBeGreaterThan(0)
  fireEvent.change(await screen.findByLabelText("Puntos"), { target: { value: "8" } })
  fireEvent.click(screen.getByRole("button", { name: "Registrar nota" }))
  await waitFor(() => expect(recorded).toBe(true))
  const request = fetchMock.mock.calls.find(([url, init]) => String(url).endsWith(`/grade-items/${itemId}/grades`) && (init as RequestInit)?.method === "POST")
  expect(JSON.parse(String((request?.[1] as RequestInit).body))).toMatchObject({ enrollment_id: enrollmentId, points: "8", attempt_id: null })
})
