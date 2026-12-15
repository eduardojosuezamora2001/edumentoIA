import { cleanup, fireEvent, render, screen } from "@testing-library/react"
import { afterEach, expect, test, vi } from "vitest"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import i18n from "../../i18n/config"
import { GuardianGrades } from "./GuardianGrades"
import { GuardianAttendance } from "./GuardianAttendance"

vi.mock("../auth/provider", () => ({ useAuth: () => ({ session: { user: { id: "guardian" } } }) }))

afterEach(cleanup)

test("combines attendance date and status filters", async () => {
  await i18n.changeLanguage("es-CR")
  render(<GuardianAttendance entries={[
    { occurs_on: "2026-03-10", status: "late", justified: false },
    { occurs_on: "2026-03-10", status: "late", justified: true },
    { occurs_on: "2026-03-10", status: "absent", justified: false },
    { occurs_on: "2025-04-12", status: "late", justified: false },
  ]} />)
  fireEvent.change(screen.getByLabelText("Fecha"), { target: { value: "2026-03-10" } })
  fireEvent.change(screen.getByLabelText("Estado"), { target: { value: "late" } })
  expect(screen.getAllByRole("row")).toHaveLength(2)
  expect(screen.getByRole("cell", { name: "Tardía" })).toBeTruthy()
  expect(screen.getByRole("cell", { name: "2" })).toBeTruthy()
  expect(screen.getByRole("cell", { name: "1" })).toBeTruthy()
})

test("combines subject and activity type filters", async () => {
  await i18n.changeLanguage("es-CR")
  render(<QueryClientProvider client={new QueryClient()}><GuardianGrades record={{
    record_id: "record", institution_id: "school", institution_name: "Colegio", student_name: "Isabel",
    current_sections: [], attendance: [], conduct: [], grades: [], assessment_grades: [],
    enrollments: ["Español", "Inglés"].map(subject => ({
      group_id: subject, subject_name: subject, group: "9-1", period: "2026",
      year: 2026, status: "active", started_at: "2026-02-01", ended_at: null, teacher_names: [],
    })),
    activities: [
      { id: "1", group_id: "Español", kind: "exam", title: "Lectura", due_at: null },
      { id: "2", group_id: "Español", kind: "quiz", title: "Vocabulario", due_at: null },
      { id: "3", group_id: "Inglés", kind: "exam", title: "Verbos", due_at: null },
    ],
  }} /></QueryClientProvider>)
  fireEvent.change(screen.getByLabelText("Materia"), { target: { value: "Español" } })
  fireEvent.change(screen.getByLabelText("Tipo de actividad"), { target: { value: "exam" } })
  expect(screen.getByText("Lectura")).toBeTruthy()
  expect(screen.queryByText("Vocabulario")).toBeNull()
  expect(screen.queryByText("Verbos")).toBeNull()
})
