import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { InPersonEnrollmentPage } from "./InPersonEnrollmentPage"

const institution = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
const section = "cff1ad8e-8e6b-48c3-a38c-6178e60daf75"
const period = "51f49883-45ad-4c32-81e0-f105c34af604"

vi.mock("../auth/provider", () => ({ useAuth: () => ({ session: { user: { id: "manager" } } }) }))
afterEach(() => { cleanup(); vi.unstubAllGlobals() })

test("shows the four relationship options and keeps the sent enrollment in its success state", async () => {
  await i18n.changeLanguage("es-CR")
  let submitted = 0
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url.endsWith("/academic/capabilities")) return Response.json({ manage: true, my_groups: false })
    if (url.includes("/academic/sections?")) return Response.json([{ id: section, name: "7-1", period_id: period, status: "active" }])
    if (url.includes("/academic/periods?")) return Response.json([{ id: period, name: "2026", status: "active" }])
    if (url.endsWith("/in-person-enrollments") && init?.method === "POST") {
      submitted++
      if (submitted === 1) return Response.json({
        detail: [{ loc: ["body", "students", 0, "section_id"], type: "enrollment_section" }],
      }, { status: 422 })
      return Response.json({ batch_id: period, email_status: "sent" }, { status: 201 })
    }
    return Response.json([])
  })
  vi.stubGlobal("fetch", fetchMock)

  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[`/institutions/${institution}/students/enrollment`]}>
      <Routes><Route path="/institutions/:institutionId/students/enrollment" element={<InPersonEnrollmentPage />} /></Routes>
    </MemoryRouter>
  </QueryClientProvider>)

  const relationship = await screen.findByLabelText("Parentesco o vínculo con el estudiante") as HTMLSelectElement
  expect(Array.from(relationship.options).map(option => option.textContent)).toEqual([
    "Selecciona el parentesco", "Padre", "Madre", "Hermano", "Tutor legal",
  ])
  fireEvent.change(relationship, { target: { value: "Madre" } })
  fireEvent.change(screen.getByLabelText("Nombre completo de la persona encargada"), { target: { value: "María Mora" } })
  fireEvent.change(screen.getByLabelText("Cédula o identificación de la persona encargada"), { target: { value: "123456789" } })
  fireEvent.change(screen.getByLabelText("Correo verificado de la persona encargada"), { target: { value: "maria@example.test" } })
  fireEvent.change(screen.getByLabelText("Nombre completo del estudiante"), { target: { value: "Lucía Mora" } })
  fireEvent.change(screen.getByLabelText("Cédula o identificación del estudiante"), { target: { value: "987654321" } })
  const birth = screen.getByLabelText("Fecha de nacimiento")
  fireEvent.change(birth, { target: { value: "2999-03-10" } })
  fireEvent.click(screen.getByRole("checkbox", { name: /Verifiqué presencialmente las identidades/ }))
  const submit = screen.getByRole("button", { name: "Matricular y enviar correo de activación" })
  fireEvent.click(submit)
  expect(birth.getAttribute("aria-invalid")).toBe("true")
  expect(screen.getByText(/entre 5 y 17 años/)).toBeTruthy()
  expect(submitted).toBe(0)

  const year = new Date().getFullYear() - 10
  fireEvent.change(birth, { target: { value: `${year}-03-10` } })
  fireEvent.click(submit)
  const sectionError = await screen.findByText("La sección seleccionada no admite esta matrícula.")
  expect(screen.getByRole("combobox", { name: /Sección/ }).getAttribute("aria-describedby")).toBe(sectionError.id)
  fireEvent.click(submit)

  expect(await screen.findByText("El servidor de correo aceptó el envío con los accesos de activación.")).toBeTruthy()
  await waitFor(() => expect(screen.queryByRole("alert")).toBeNull())
})
