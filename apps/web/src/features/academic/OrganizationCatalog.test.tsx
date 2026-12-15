import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { OrganizationCatalog } from "./OrganizationCatalog"

vi.mock("../auth/provider", () => ({
  useAuth: () => ({ session: { user: { id: "authority" } } }),
}))

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

const organization = "c5cf6abd-04a4-40dc-a639-cdcaf3910b1c"
const version = "0685049a-a7d1-e99c-f29b-64e2be327637"

async function showCatalog(cycles: { code: string; grades: number[] }[]) {
  await i18n.changeLanguage("es-CR")
  const request = vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === "POST") {
      return Response.json({ id: version, kind: "subject", code: "ESP", name: "Español" })
    }
    if (url.endsWith("/cycles")) return Response.json(cycles)
    if (url.endsWith("/publication-capability")) return Response.json(true)
    return Response.json([])
  })
  vi.stubGlobal("fetch", request)
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={[`/organizations/${organization}/academic-catalog`]}>
        <Routes>
          <Route path="/organizations/:organizationId/academic-catalog" element={<OrganizationCatalog />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  )
  fireEvent.click(await screen.findByRole("button", { name: "Crear en el catálogo" }))
  await screen.findByRole("dialog", { name: "Crear en el catálogo" })
  return request
}

test("selects a MEP cycle and grade and sends the matching document scope", async () => {
  const request = await showCatalog([
    { code: "mep_cycle_1", grades: [1, 2, 3] },
    { code: "mep_cycle_2", grades: [4, 5, 6] },
  ])
  const cycle = screen.getByRole("combobox", { name: "Ciclo educativo" })
  fireEvent.change(cycle, { target: { value: "mep_cycle_2" } })
  expect(screen.getByRole("option", { name: "4.º grado" })).toBeTruthy()
  fireEvent.change(cycle, { target: { value: "mep_cycle_1" } })
  expect(screen.queryByRole("option", { name: "4.º grado" })).toBeNull()
  fireEvent.change(screen.getByRole("combobox", { name: "Grado" }), { target: { value: "1" } })
  fireEvent.click(await screen.findByRole("checkbox", { name: "Adjuntar normativa oficial (PDF)" }))
  expect(screen.queryByRole("combobox", { name: "Planeamiento de la organización" })).toBeNull()
  expect(screen.getByText("El documento aplica a 1.º grado.")).toBeTruthy()
  const pdf = new File(["%PDF-1.7"], "programa.pdf", { type: "application/pdf" })
  const input = screen.getByLabelText("PDF", { exact: true })
  fireEvent.change(input, { target: { files: [pdf] } })
  fireEvent.change(screen.getByRole("textbox", { name: "Referencia de la fuente oficial" }), { target: { value: "MEP-123" } })
  fireEvent.click(screen.getByRole("checkbox", { name: "Confirmo que revisé el documento y verifiqué su fuente oficial." }))
  fireEvent.change(screen.getByRole("textbox", { name: "Código" }), { target: { value: "ESP" } })
  fireEvent.change(screen.getByRole("textbox", { name: "Nombre" }), { target: { value: "Español" } })
  fireEvent.change(screen.getByRole("combobox", { name: "Tipo" }), { target: { value: "subject" } })
  // jsdom serializes native file inputs as an empty File. Supply the selected PDF
  // at the FormData boundary to exercise the request built by the submit handler.
  const read = FormData.prototype.get
  const get = vi.spyOn(FormData.prototype, "get").mockImplementation(function (this: FormData, name: string) {
    return name === "pdf" ? pdf : read.call(this, name)
  })
  try {
    fireEvent.submit(input.closest("form")!)
    await waitFor(() => {
      const call = request.mock.calls.find(([, init]) => init?.method === "POST")
      expect(call?.[1]?.body).toBe(pdf)
      const url = new URL(call![0])
      expect(url.pathname).toMatch(/academic-catalog\/with-regulation$/)
      expect(Object.fromEntries(url.searchParams)).toEqual({
        code: "ESP", name: "Español", kind: "subject", cycle_code: "mep_cycle_1",
        grade_position: "1", evidence_ref: "MEP-123", level_position: "1", analyze_pdf: "true",
      })
    })
  } finally {
    get.mockRestore()
  }
})

test("the standard catalog does not ask for a cycle, grade or document scope by default", async () => {
  await showCatalog([])
  expect(screen.queryByRole("combobox", { name: "Ciclo educativo" })).toBeNull()
  expect(screen.queryByRole("combobox", { name: "Grado" })).toBeNull()
  expect(screen.queryByRole("spinbutton")).toBeNull()
})
