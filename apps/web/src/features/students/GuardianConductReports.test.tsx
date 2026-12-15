import { cleanup, fireEvent, render, screen } from "@testing-library/react"
import { afterEach, expect, test } from "vitest"
import i18n from "../../i18n/config"
import { GuardianConductReports } from "./GuardianConductReports"

afterEach(cleanup)

test("combines the category and Costa Rica incident year", async () => {
  await i18n.changeLanguage("es-CR")
  const base = { reference_points: 5, proposed_action: null }
  render(<GuardianConductReports reports={[
    { ...base, id: "1", category: "minor", occurred_at: "2026-01-01T03:00:00Z", description: "Incidente de diciembre",
      issuer_name: "Laura Méndez", subject_name: "Español" },
    { ...base, id: "2", category: "very_minor", occurred_at: "2025-10-01T12:00:00Z", description: "Otra categoría" },
    { ...base, id: "3", category: "minor", occurred_at: "2026-05-01T12:00:00Z", description: "Otro año" },
  ]} />)
  fireEvent.change(screen.getByRole("combobox", { name: "Categoría de falta" }), { target: { value: "minor" } })
  fireEvent.change(screen.getByRole("textbox", { name: "Año lectivo" }), { target: { value: "2025" } })
  expect(screen.getAllByRole("row")).toHaveLength(2)
  expect(screen.queryByText("Incidente de diciembre")).toBeNull()
  fireEvent.click(screen.getByRole("button", { name: "Ver" }))
  expect(await screen.findByRole("dialog", { name: "Detalle de la boleta" })).toBeTruthy()
  expect(screen.getByText("Incidente de diciembre")).toBeTruthy()
  expect(screen.getByText("Laura Méndez")).toBeTruthy()
  expect(screen.getByText("Español")).toBeTruthy()
  expect(screen.queryByText("Otra categoría")).toBeNull()
  expect(screen.queryByText("Otro año")).toBeNull()
})
