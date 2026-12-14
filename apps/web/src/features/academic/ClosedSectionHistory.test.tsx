import { cleanup, fireEvent, render, screen } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter } from "react-router-dom"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { ClosedSectionHistory } from "./ClosedSectionHistory"
import { allOptions } from "./classroom-setup-options"

vi.mock("./classroom-setup-options", () => ({ allOptions: vi.fn() }))
afterEach(cleanup)

test("finds a closed section by school year and by date within the period", async () => {
  await i18n.changeLanguage("es-CR")
  const fixtures: Record<string, Awaited<ReturnType<typeof allOptions>>> = {
    groups: [
      { id: "g24", status: "closed", offering_id: "o24" },
      { id: "g25", status: "closed", offering_id: "o25" },
    ],
    periods: [
      { id: "p24", starts_on: "2024-02-01", ends_on: "2024-12-31" },
      { id: "p25", starts_on: "2025-02-01", ends_on: "2025-12-31" },
    ],
    offerings: [
      { id: "o24", period_id: "p24", program_subject_id: "ps" },
      { id: "o25", period_id: "p25", program_subject_id: "ps" },
    ],
    sections: [{ id: "s24", name: "Sección 7-1" }, { id: "s25", name: "Sección 8-1" }],
    "section-groups": [
      { id: "l24", group_id: "g24", section_id: "s24" },
      { id: "l25", group_id: "g25", section_id: "s25" },
    ],
    "program-subjects": [{ id: "ps", subject_id: "subject" }],
    subjects: [{ id: "subject", name: "Español" }],
  }
  vi.mocked(allOptions).mockImplementation(async (_institution, resource) => fixtures[resource] ?? [])
  render(<QueryClientProvider client={new QueryClient()}>
    <MemoryRouter><ClosedSectionHistory institution="school" token="admin" /></MemoryRouter>
  </QueryClientProvider>)

  await screen.findByText("Sección 8-1")
  expect(screen.getByText("Sección 7-1")).toBeTruthy()
  fireEvent.change(screen.getByLabelText("Año lectivo"), { target: { value: "2025" } })
  expect(screen.queryByText("Sección 7-1")).toBeNull()
  expect(screen.getByRole("link", { name: "Ver calificaciones de Español" }).getAttribute("href"))
    .toBe("/institutions/school/classrooms/g25/grades")

  fireEvent.change(screen.getByLabelText("Fecha dentro del período lectivo"), { target: { value: "2024-06-01" } })
  expect(screen.queryByText("Sección 8-1")).toBeNull()
  fireEvent.change(screen.getByLabelText("Año lectivo"), { target: { value: "" } })
  expect(screen.getByText("Sección 7-1")).toBeTruthy()
})
