import { cleanup, fireEvent, render, screen, within } from "@testing-library/react"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { StudentHistoryTabs } from "./StudentHistoryTabs"

afterEach(() => { cleanup(); vi.useRealTimers() })

test("filters the grade table by the classroom's school year", async () => {
  await i18n.changeLanguage("es-CR")
  vi.setSystemTime(new Date("2026-12-14T18:00:00Z"))
  render(<StudentHistoryTabs records={[{
    record_id: "record", institution_id: "school", student_name: "Isabel", institution_name: "Colegio",
    current_sections: [], attendance: [
      { occurs_on: "2025-03-10", status: "late", justified: true },
      { occurs_on: "2025-03-10", status: "late", justified: false },
      { occurs_on: "2025-03-10", status: "absent", justified: false },
    ], assessment_grades: [], activities: [], conduct: [],
    section_history: [{
      id: "membership", section_id: "section", code: "8-1", period: "2025", year: 2025,
      started_at: "2025-02-01", ended_at: "2025-12-31",
    }],
    enrollments: [2025, 2026].map(year => ({
      group_id: String(year), group: String(year), period: String(year), year,
      status: "active", started_at: `${year}-02-01`, ended_at: null, teacher_names: [],
    })),
    grades: [2025, 2026].map(year => ({
      group_id: String(year), activity_id: String(year), activity_title: `Examen ${year}`,
      kind: "exam", points: "9", max_points: "10", recorded_at: "2026-12-14",
    })),
  }]} />)
  expect(screen.getByText("8-1")).toBeTruthy()
  fireEvent.click(screen.getByRole("tab", { name: "Matrículas" }))
  expect(screen.getByText("Finalizada")).toBeTruthy()
  fireEvent.click(screen.getByRole("tab", { name: "Calificaciones" }))
  const panel = within(screen.getByRole("tabpanel"))
  expect(panel.getByRole("table")).toBeTruthy()
  expect(panel.getByLabelText("Año lectivo")).toHaveProperty("value", "2026")
  expect(panel.queryByRole("option", { name: "Todos los años" })).toBeNull()
  fireEvent.change(panel.getByLabelText("Año lectivo"), { target: { value: "2025" } })
  expect(panel.getByText("Examen 2025")).toBeTruthy()
  expect(panel.queryByText("Examen 2026")).toBeNull()
  expect(panel.getByText("Nota final")).toBeTruthy()
  fireEvent.change(panel.getByLabelText("Año lectivo"), { target: { value: "2026" } })
  expect(panel.getByText("Examen 2026")).toBeTruthy()
  expect(panel.queryByText("Examen 2025")).toBeNull()
  fireEvent.click(screen.getByRole("tab", { name: "Asistencia" }))
  const attendance = within(screen.getByRole("tabpanel"))
  expect(attendance.getAllByText("Colegio")).toHaveLength(1)
  expect(attendance.getByRole("table")).toBeTruthy()
  expect(attendance.getByRole("columnheader", { name: "Tardía" })).toBeTruthy()
  expect(attendance.getByRole("cell", { name: "2" })).toBeTruthy()
  expect(attendance.getByRole("cell", { name: "1" })).toBeTruthy()
  expect(attendance.getByRole("cell", { name: "Tardía · 1" })).toBeTruthy()
})
