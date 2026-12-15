import { cleanup, render, screen } from "@testing-library/react"
import { afterEach, expect, test } from "vitest"
import i18n from "../../i18n/config"
import { ConductScore } from "./ConductScore"

afterEach(cleanup)

test("applies the 65 point minimum to I, II and III cycles for the current enrollment year", async () => {
  await i18n.changeLanguage("es-CR")
  render(<ConductScore
    enrollments={[{ group: "ESP-07-1", year: 2026, status: "active" }]}
    reports={[
      { occurred_at: "2026-06-01T12:00:00-06:00", reference_points: 36 },
      { occurred_at: "2025-06-01T12:00:00-06:00", reference_points: 10 },
    ]}
  />)
  expect(screen.getByText("Nota de conducta: 64/100 · Reprobado en conducta")).toBeTruthy()
  expect(screen.getByText("Mínima para aprobar: 65")).toBeTruthy()
})

test("applies the 70 point minimum to Diversified Education", async () => {
  await i18n.changeLanguage("es-CR")
  render(<ConductScore
    enrollments={[{ group: "10-1", year: 2026, status: "active" }]}
    reports={[{ occurred_at: "2026-06-01T12:00:00-06:00", reference_points: 31 }]}
  />)
  expect(screen.getByText("Nota de conducta: 69/100 · Reprobado en conducta")).toBeTruthy()
  expect(screen.getByText("Mínima para aprobar: 70")).toBeTruthy()
})

test("shows warning and passing states in addition to the failed state", async () => {
  await i18n.changeLanguage("es-CR")
  const props = {
    enrollments: [{ group: "10-1", year: 2026, status: "active" }],
    reports: [{ occurred_at: "2026-06-01T12:00:00-06:00", reference_points: 30 }],
  }
  const { rerender } = render(<ConductScore {...props} />)
  expect(screen.getByText("Nota de conducta: 70/100 · Cerca del mínimo")).toBeTruthy()
  rerender(<ConductScore {...props} reports={[{ occurred_at: "2026-06-01T12:00:00-06:00", reference_points: 20 }]} />)
  expect(screen.getByText("Nota de conducta: 80/100 · Sobre el mínimo")).toBeTruthy()
})
