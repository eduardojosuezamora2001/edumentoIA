import { ActivityEditor } from "./ActivityEditor"
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react"
import { afterEach, beforeEach, expect, test, vi } from "vitest"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { AttemptPage } from "./AttemptPage"
import { QuestionEditor } from "./QuestionEditor"
import { MatchingQuestion } from "./MatchingBoard"
import { MatchingQuestionFields } from "./QuestionFields"
import i18n from "../../i18n/config"

const id = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
const t = i18n.getFixedT(null, "classroom")

test("moving a category keeps the order of the options", () => {
  const first = { id: "a", left: "Categoría A", right: "Opción A" }
  const second = { id: "b", left: "Categoría B", right: "Opción B" }
  const setPairRows = vi.fn()
  const setOptionOrder = vi.fn()
  render(
    <MatchingQuestionFields pairRows={[first, second]} setPairRows={setPairRows}
      optionRows={[first, second]} setOptionOrder={setOptionOrder} />
  )
  fireEvent.keyDown(screen.getByRole("button", { name: /Mover categoría 1/ }), { key: "ArrowDown" })
  expect(setPairRows).toHaveBeenCalledWith([second, first])
  expect(setOptionOrder).toHaveBeenCalledWith(["a", "b"])
})

test("matching reassigns an option and lets the student remove its link", () => {
  const onChange = vi.fn()
  const props = {
    left: ["Categoría A", "Categoría B"],
    right: ["Opción A", "Opción B"],
    onChange,
  }
  const { rerender } = render(
    <MatchingQuestion {...props} value={{ "Categoría A": "Opción B" }} />
  )
  fireEvent.click(screen.getByRole("button", { name: /Categoría B/ }))
  fireEvent.click(screen.getByRole("button", { name: /Opción B/ }))
  expect(onChange).toHaveBeenLastCalledWith({ "Categoría B": "Opción B" })

  rerender(<MatchingQuestion {...props} value={{ "Categoría B": "Opción B" }} />)
  fireEvent.click(screen.getByRole("button", { name: /Categoría B/ }))
  fireEvent.click(screen.getByRole("button", { name: i18n.t("classroom:removeMatchingLink") }))
  expect(onChange).toHaveBeenLastCalledWith({})
})
vi.mock("../auth/provider", () => ({
  useAuth: () => ({
    session: {
      user: { id: "c2df1ad8-8e6b-48c3-a38c-6178e60daf75" },
    },
  }),
}))
beforeEach(async () => {
  await i18n.changeLanguage("es-CR")
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})
const wrap = (child: React.ReactNode) => (
  <QueryClientProvider
    client={
      new QueryClient({
        defaultOptions: {
          queries: { retry: false },
          mutations: { retry: false },
        },
      })
    }
  >
    {child}
  </QueryClientProvider>
)

test("student autosaves with server revision and submits without receiving solutions", async () => {
  const attempt = {
    id,
    status: "in_progress",
    number: 1,
    revision: 0,
    server_time: new Date().toISOString(),
    expires_at: new Date(Date.now() + 60000).toISOString(),
    answers: {},
    grades: null,
    questions: [
      {
        id,
        kind: "single",
        prompt: "Elige una opción",
        points: "5",
        options: [
          { id: "a", text: "Primera" },
          { id: "b", text: "Segunda" },
        ],
      },
      {
        id: "a9f48770-5ab8-43dd-9144-9af53378d56d",
        kind: "short",
        prompt: "Explica tu respuesta",
        points: "2",
        options: [],
      },
    ],
  }
  const fetchMock = vi
    .fn()
    .mockImplementation(async (url: string, init: RequestInit) => {
      if (url.endsWith("/access"))
        return { ok: true, json: async () => ({ teacher: false }) }
      if (init.method === "PUT" || init.method === "POST") {
        const body = JSON.parse(String(init.body))
        return {
          ok: true,
          json: async () => ({
            ...attempt,
            answers: body.answers,
            revision: body.revision + 1,
            status: url.endsWith("/submit") ? "graded" : "in_progress",
          }),
        }
      }
      return { ok: true, json: async () => attempt }
    })
  vi.stubGlobal("fetch", fetchMock)
  render(
    wrap(
      <MemoryRouter
        initialEntries={[`/institutions/${id}/classrooms/${id}/attempts/${id}`]}
      >
        <Routes>
          <Route
            path="/institutions/:institutionId/classrooms/:groupId/attempts/:attemptId"
            element={<AttemptPage />}
          />
          <Route
            path="/institutions/:institutionId/classrooms/:groupId"
            element={<h1>Español</h1>}
          />
        </Routes>
      </MemoryRouter>
    )
  )
  const answer = await screen.findByRole("radio", { name: "Primera" })
  await waitFor(
    () => expect((answer as HTMLInputElement).disabled).toBe(false),
    { timeout: 2500 }
  )
  fireEvent.click(screen.getByRole("button", { name: "Siguiente pregunta" }))
  expect(screen.getByText(/Explica tu respuesta/)).toBeTruthy()
  expect(screen.queryByRole("radio", { name: "Primera" })).toBeNull()
  fireEvent.click(screen.getByRole("button", { name: "Pregunta anterior" }))
  fireEvent.click(screen.getByRole("radio", { name: "Primera" }))
  expect(screen.getByRole("button", { name: "Pregunta 1, contestada" })).toBeTruthy()
  await waitFor(
    () =>
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("/answers"),
        expect.objectContaining({
          method: "PUT",
          body: JSON.stringify({ revision: 0, answers: { [id]: "a" } }),
        })
      ),
    { timeout: 3000 }
  )
  await waitFor(() =>
    expect(screen.getByRole("status").textContent).toContain("Guardado")
  )
  fireEvent.click(screen.getByRole("button", { name: "Enviar evaluación" }))
  expect(await screen.findByRole("alertdialog")).toBeTruthy()
  fireEvent.click(screen.getByRole("button", { name: /^Confirmar$/ }))
  expect(await screen.findByRole("heading", { name: "Español" })).toBeTruthy()
  expect(screen.queryByText("Respuestas correctas")).toBeNull()
  expect(fetchMock).toHaveBeenCalledWith(
    expect.stringContaining("/submit"),
    expect.objectContaining({
      body: JSON.stringify({ revision: 1, answers: { [id]: "a" } }),
    })
  )
})

test("question editor validates the subject and creates a reviewed manual version", async () => {
  const fetchMock = vi
    .fn()
    .mockImplementation(async (_url: string, init: RequestInit) => ({
      ok: true,
      json: async () => ({
        id,
        version: 1,
        content: {
          ...JSON.parse(String(init.body)),
          points: String(JSON.parse(String(init.body)).points),
        },
      }),
    }))
  vi.stubGlobal("fetch", fetchMock)
  const onDone = vi.fn()
  render(
    wrap(
      <QuestionEditor
        institution={id}
        group={id}
        token="test-token"
        edit={null}
        onDone={onDone}
      />
    )
  )
  fireEvent.change(screen.getByLabelText("Enunciado"), {
    target: { value: "¿Qué opción corresponde?" },
  })
  fireEvent.change(screen.getByLabelText("Identificador de asignatura"), {
    target: { value: "invalid" },
  })
  fireEvent.change(
    screen.getByRole("textbox", { name: i18n.t("classroom:answer") + " 1" }),
    { target: { value: "A" } }
  )
  fireEvent.change(
    screen.getByRole("textbox", { name: i18n.t("classroom:answer") + " 2" }),
    { target: { value: "B" } }
  )
  fireEvent.click(
    screen.getByRole("radio", {
      name: i18n.t("classroom:correctChoice") + " 1",
    })
  )
  fireEvent.click(screen.getByRole("button", { name: "Guardar" }))
  expect(await screen.findByRole("alert")).toBeTruthy()
  expect(fetchMock).not.toHaveBeenCalled()
  fireEvent.change(screen.getByLabelText("Identificador de asignatura"), {
    target: { value: id },
  })
  expect(screen.queryByLabelText("Estado")).toBeNull()
  fireEvent.click(screen.getByRole("button", { name: "Guardar" }))
  await waitFor(() => expect(onDone).toHaveBeenCalled())
  const payload = JSON.parse(fetchMock.mock.calls[0]![1].body)
  expect(payload.state).toBe("approved")
  expect(payload.expected).toEqual(["1"])
})

test("opens question forms directly and confirms the modified question numbers", async () => {
  const secondId = "16c848f6-0634-4f7c-a40b-7aea91734a00"
  const questions = [id, secondId].map((questionId, index) => ({
    id: questionId, version: 1, content: {
      kind: "essay", prompt: "Enunciado " + (index + 1), options: [], expected: [],
      pairs: {}, points: "2", difficulty: "medium", subject_id: id,
      objectives: [], feedback: "", state: "approved",
    },
  }))
  vi.stubGlobal("fetch", vi.fn(async () => Response.json(questions)))
  render(wrap(<ActivityEditor institution={id} group={id} token={id} subjectId={id}
    mode="questions" questions={questions} onDone={vi.fn()} edit={{
      id, group_id: id, status: "draft", revision: 1, content: {
        title: "Examen", kind: "exam", description: "", instructions: "",
        opens_at: "2028-01-01T08:00:00Z", closes_at: "2028-01-01T09:00:00Z",
        points: "4", duration_minutes: 60, max_attempts: 1, submission_mode: "individual",
        rubric: "", resources: [],
        questions: questions.map((question) => ({ question_id: question.id, points: "2" })),
      },
    }} />))
  expect(screen.getByRole("textbox", { name: t("prompt") })).toBeTruthy()
  fireEvent.change(screen.getByRole("textbox", { name: t("prompt") }), {
    target: { value: "Enunciado actualizado" },
  })
  fireEvent.click(screen.getByRole("button", { name: t("readyQuestionNumber", { number: 2 }) }))
  expect(screen.getByRole("button", { name: t("pendingQuestionNumber", { number: 1 }) })).toBeTruthy()
  fireEvent.click(screen.getByRole("button", { name: t("saveDraft") }))
  expect(await screen.findByText(t("confirmModifiedQuestions", { numbers: "1" }))).toBeTruthy()
})

test("creates the activity draft before enabling question authoring", async () => {
  const fetchMock = vi.fn(async (_url: string, init: RequestInit) => {
    const content = JSON.parse(String(init.body))
    content.points = String(content.points)
    return Response.json({ id, group_id: id, revision: 1, status: "draft", content })
  })
  vi.stubGlobal("fetch", fetchMock)
  const saved = vi.fn()
  render(
    wrap(
      <ActivityEditor
        institution={id}
        group={id}
        token={id}
        subjectId={id}
        edit={null}
        questions={[]}
        onDone={vi.fn()}
        onSaved={saved}
      />
    )
  )
  expect(screen.queryByRole("button", { name: t("newQuestion") })).toBeNull()
  fireEvent.change(screen.getByLabelText(t("title")), {
    target: { value: "Listening A1" },
  })
  fireEvent.change(screen.getByLabelText(t("opens")), {
    target: { value: "2028-01-01T08:00" },
  })
  fireEvent.change(screen.getByLabelText(t("closes")), {
    target: { value: "2028-01-01T09:00" },
  })
  fireEvent.click(screen.getByRole("button", { name: t("newActivity") }))
  await waitFor(() => expect(saved).toHaveBeenCalledOnce())
  expect(fetchMock.mock.calls[0]?.[0]).toContain("publish_now=false")
  expect(JSON.parse(String(fetchMock.mock.calls[0]?.[1].body)).questions).toEqual([])
  expect(saved.mock.calls[0]?.[0].status).toBe("draft")
})
