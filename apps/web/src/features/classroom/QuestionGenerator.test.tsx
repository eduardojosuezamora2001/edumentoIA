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
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit) => {
      let data: unknown = []
      if (url.endsWith("/references"))
        data = [
          {
            edition_id: id,
            edition_number: 1,
            kind: "curriculum",
            version_id: id,
            version_number: 1,
            document_title: "Fuente autorizada",
            provenance: "Synthetic",
            license: "Synthetic",
          },
        ]
      else if (url.includes("/question-generations")) {
        if (init.method === "POST")
          requests.push({ url, body: JSON.parse(String(init.body)) })
        data = {
          id,
          status: "ready",
          attempts: 1,
          error_code: null,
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
  fireEvent.click(await screen.findByRole("checkbox", { name: "Fuente autorizada · v1" }))
  fireEvent.change(screen.getByLabelText("Tema y objetivos de las preguntas"), {
    target: { value: "Redes seguras" },
  })
  fireEvent.change(screen.getByLabelText("Cantidad de preguntas (1–5)"), {
    target: { value: "1" },
  })
  fireEvent.click(screen.getByRole("button", { name: "Generar borradores" }))
  expect(
    await screen.findByText("La unidad enseña redes seguras.")
  ).toBeTruthy()
  expect(requests[0].body.version_ids).toEqual([id])
  expect(
    requests.filter((item) => item.url.endsWith("/questions"))
  ).toHaveLength(0)
  fireEvent.click(
    screen.getByRole("button", { name: "Revisar y editar pregunta" })
  )
  expect((screen.getByLabelText("Estado") as HTMLSelectElement).value).toBe(
    "draft"
  )
  fireEvent.change(screen.getByLabelText("Estado"), {
    target: { value: "approved" },
  })
  fireEvent.click(screen.getByRole("button", { name: "Guardar" }))
  expect(await screen.findByRole("alertdialog")).toBeTruthy()
  fireEvent.click(screen.getByRole("button", { name: /^Confirmar$/ }))
  await waitFor(() =>
    expect(
      requests.filter((item) => item.url.endsWith("/questions"))
    ).toHaveLength(1)
  )
  const saved = requests.at(-1)!.body
  expect(saved.generation_job_id).toBe(id)
  expect(saved.generation_index).toBe(0)
  expect(saved.expected).toEqual(["1"])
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
  expect(screen.queryByRole("button", { name: "Generate drafts" })).toBeNull()
  expect(
    screen.getByText(
      "Configure the AI service to generate questions from your sources."
    )
  ).toBeTruthy()
})
