import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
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
  const onActivitySaved = vi.fn()
  let generationCreated = false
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
      } else if (url.endsWith("/question-generations")) {
        data = generationCreated ? [{ id, status: "ready", topic: "Redes seguras", created_at: "2026-01-01T00:00:00Z" }] : []
      } else if (url.includes("/question-generations")) {
        if (init.method === "POST") {
          generationCreated = true
          requests.push({ url, body: JSON.parse(String(init.body)) })
        }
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
      } else if (url.includes("/activities?generation_id=") && init.method === "POST") {
        const body = JSON.parse(String(init.body))
        requests.push({ url, body })
        data = { id, group_id: id, revision: 1, status: "draft", content: { description: "", instructions: "", duration_minutes: 60, max_attempts: 1, submission_mode: "individual", rubric: "", resources: [], ...body, points: String(body.points) } }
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
          onActivitySaved={onActivitySaved}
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
  fireEvent.click(screen.getByRole("button", { name: /Selección única/ }))
  fireEvent.change(screen.getAllByLabelText("Cantidad (0–5)")[0], {
    target: { value: "1" },
  })
  fireEvent.click(screen.getByRole("button", { name: "Generar cuestionario" }))
  const preview = await screen.findByRole("button", { name: i18n.t("classroom:preview") })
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
  fireEvent.click(preview)
  const saveLabel = i18n.t("classroom:saveToTeacherActivities")
  expect((await screen.findByRole<HTMLButtonElement>("button", { name: saveLabel })).disabled).toBe(true)
  expect(screen.getByDisplayValue(question.prompt)).toBeTruthy()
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
  fireEvent.click(await screen.findByRole("button", { name: i18n.t("classroom:preview") }))
  fireEvent.click(await screen.findByRole("button", { name: saveLabel }))
  await waitFor(() => expect(onActivitySaved).toHaveBeenCalledWith(expect.objectContaining({ status: "draft" })))
  expect(requests.at(-1)).toEqual(expect.objectContaining({
    url: expect.stringContaining("/activities?generation_id=" + id),
    body: expect.objectContaining({ title: "Redes seguras", kind: "exam", points: "1.00", questions: [{ question_id: id, points: "1" }] }),
  }))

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
