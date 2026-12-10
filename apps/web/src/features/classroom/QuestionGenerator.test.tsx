import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter } from "react-router-dom"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { QuestionGenerator } from "./QuestionGenerator"

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})
const id = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
const planningUrl = "https://www.mep.go.cr/planeamiento.pdf"
const question = {
  kind: "single",
  prompt: "¿Qué enseña la unidad?",
  options: [
    { id: "a", text: "Redes seguras" },
    { id: "b", text: "Otro tema" },
  ],
  expected: ["a"],
  pairs: {},
  points: "1",
  difficulty: "medium",
  subject_id: id,
  objectives: [],
  feedback: "Revisar las fuentes",
  state: "draft",
}

test("queues a sourced job and requires explicit review before saving an approved question", async () => {
  await i18n.changeLanguage("es-CR")
  const requests: { url: string; body: Record<string, unknown> }[] = []
  let planningRequests = 0
  let guidelineRequests = 0
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit) => {
      let data: unknown = []
      if (url.endsWith("/academic-catalog/classrooms/" + id + "/reference")) {
        if (++planningRequests === 1) return Response.json({}, { status: 503 })
        data = {
          provisioned: true,
          catalog_item: null,
          reference: null,
          regulation: {
            id, title: "Planeamiento Español", number: 1, level_position: 7,
            evidence_ref: planningUrl, published_at: "2026-01-01T00:00:00Z", index_status: "ready",
          },
        }
      } else if (url.endsWith("/exam-guideline")) {
        if (++guidelineRequests === 1) return Response.json({}, { status: 503 })
        data = { required: false, guideline: null }
      } else if (url.includes("/question-generations")) {
        if (init.method === "POST")
          requests.push({ url, body: JSON.parse(String(init.body)) })
        data = {
          id,
          status: "ready",
          attempts: 1,
          error_code: null,
          activity_kind: "exam",
          topic: "Redes seguras",
          results: [
            {
              content: question,
              sources: [
                {
                  chunk_id: id,
                  version_id: id,
                  page: 2,
                  section: "Redes",
                  quote: "La unidad enseña redes seguras.",
                  document_title: "Fuente autorizada",
                  version_number: 1,
                },
              ],
            },
          ],
        }
      } else if (url.includes("/activities?publish_now=false") && init.method === "POST") {
        const body = JSON.parse(String(init.body))
        requests.push({ url, body })
        data = { id, group_id: id, revision: 1, status: "draft", content: { ...body, points: String(body.points) } }
      } else if (url.endsWith("/questions")) {
        const body = JSON.parse(String(init.body))
        requests.push({ url, body })
        data = { id, version: 1, content: { ...body, points: "1" } }
      }
      return { ok: true, json: async () => data }
    })
  )
  render(
    <MemoryRouter>
      <QueryClientProvider
        client={
          new QueryClient({ defaultOptions: { queries: { retry: false } } })
        }
      >
        <QuestionGenerator
          institution={id}
          group={id}
          token="test-token"
          available
        />
      </QueryClientProvider>
    </MemoryRouter>
  )
  expect(screen.getByRole<HTMLButtonElement>("button", { name: "Generar cuestionario" }).disabled).toBe(true)
  fireEvent.click(await screen.findByRole("button", { name: "Reintentar carga del planeamiento" }))
  fireEvent.click(await screen.findByRole("button", { name: "Reintentar carga del lineamiento" }))
  await waitFor(() => expect(screen.getByRole<HTMLButtonElement>("button", { name: "Generar cuestionario" }).disabled).toBe(false))
  expect(await screen.findByText("Planeamiento Español · v1")).toBeTruthy()
  expect(screen.getByRole("link", { name: "Abrir fuente oficial" }).getAttribute("href")).toBe(planningUrl)
  expect(screen.getByRole("button", { name: "Descargar PDF" })).toBeTruthy()
  fireEvent.drop(screen.getByText("Arrastrá tus archivos PDF aquí").parentElement!, {
    dataTransfer: { files: [new File(["%PDF-1.4\n%%EOF"], "Lectura.pdf", { type: "application/pdf" })] },
  })
  expect(screen.getByText("Lectura.pdf")).toBeTruthy()
  fireEvent.change(screen.getByLabelText("Tema y objetivos de la actividad"), {
    target: { value: "Redes seguras" },
  })
  fireEvent.change(screen.getByLabelText("Cantidad de preguntas (1–5)"), {
    target: { value: "1" },
  })
  fireEvent.click(screen.getByRole("button", { name: "Generar cuestionario" }))
  expect(
    await screen.findByText("La unidad enseña redes seguras.")
  ).toBeTruthy()
  expect(requests[0].url).toContain("/question-generations/from-planning")
  expect(requests[0].body.planning_id).toBe(id)
  expect(requests[0].body.activity_kind).toBe("exam")
  expect(requests[0].body.output_format).toBe("questionnaire")
  expect(requests[0].body.kind).toBeUndefined()
  expect(requests[0].body.version_ids).toBeUndefined()
  expect(requests[0].body.files).toEqual([{ name: "Lectura.pdf", pdf_base64: btoa("%PDF-1.4\n%%EOF") }])
  expect(
    requests.filter((item) => item.url.endsWith("/questions"))
  ).toHaveLength(0)
  expect(screen.getByRole<HTMLButtonElement>("button", { name: "Agregar a actividades" }).disabled).toBe(true)
  fireEvent.click(screen.getByRole("button", { name: "Previsualizar evaluación" }))
  const preview = within(await screen.findByRole("dialog", { name: "Previsualizar evaluación" }))
  fireEvent.click(preview.getByRole("radio", { name: "Redes seguras" }))
  fireEvent.click(preview.getByRole("button", { name: "Comprobar respuesta" }))
  expect(await preview.findByText("Respuesta correcta")).toBeTruthy()
  fireEvent.click(preview.getByRole("button", { name: "Revisar y editar pregunta" }))
  fireEvent.click(screen.getByRole("button", { name: "Guardar" }))
  expect(await screen.findByRole("alertdialog")).toBeTruthy()
  expect(requests.filter((item) => item.url.endsWith("/questions"))).toHaveLength(0)
  fireEvent.click(screen.getByRole("button", { name: /^Confirmar$/ }))
  await waitFor(() =>
    expect(
      requests.filter((item) => item.url.endsWith("/questions"))
    ).toHaveLength(1)
  )
  const saved = requests.at(-1)!.body
  expect(saved.generation_job_id).toBe(id)
  expect(saved.generation_index).toBe(0)
  expect(saved.expected).toEqual(question.expected)
  expect(saved.state).toBe("approved")
  const add = screen.getByRole<HTMLButtonElement>("button", { name: "Agregar a actividades" })
  await waitFor(() => expect(add.disabled).toBe(false))
  fireEvent.click(add)
  expect(screen.getByDisplayValue("Redes seguras")).toBeTruthy()
  expect(screen.getByDisplayValue("Examen")).toBeTruthy()
  fireEvent.change(screen.getByLabelText(i18n.t("classroom:opens")), { target: { value: "2027-01-15T08:00" } })
  fireEvent.change(screen.getByLabelText(i18n.t("classroom:closes")), { target: { value: "2027-01-15T09:00" } })
  fireEvent.click(screen.getByRole("button", { name: i18n.t("classroom:newActivity") }))
  await waitFor(() => expect(requests.at(-1)).toEqual(expect.objectContaining({
    url: expect.stringContaining("/activities?publish_now=false"),
    body: expect.objectContaining({ kind: "exam", points: 1, questions: [{ question_id: id, points: "1" }] }),
  })))
})

test("does not expose the generation form when AI is unavailable", async () => {
  await i18n.changeLanguage("en")
  render(
    <MemoryRouter>
      <QueryClientProvider client={new QueryClient()}>
        <QuestionGenerator
          institution={id}
          group={id}
          token="test-token"
          available={false}
        />
      </QueryClientProvider>
    </MemoryRouter>
  )
  expect(screen.queryByLabelText("Activity type")).toBeNull()
  expect(
    screen.getByText(
      "Configure the AI service to generate questions from your sources."
    )
  ).toBeTruthy()
})
