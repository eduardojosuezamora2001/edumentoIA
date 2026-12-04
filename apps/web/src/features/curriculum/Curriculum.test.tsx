import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react"
import { afterEach, beforeEach, expect, test, vi } from "vitest"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { Assistant, AnswerView } from "./Assistant"
import i18n from "../../i18n/config"

const id = "c2df1ad8-8e6b-48c3-a38c-6178e60daf75"
beforeEach(async () => {
  await i18n.changeLanguage("es-CR")
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

test("RAG chat sends authorized version selection and renders server citations", async () => {
  let answered = false
  const answer = {
    supported: true,
    answer: "Borrador con respaldo.",
    kind: "ai_suggestion",
    conversation_id: id,
    citations: [
      {
        chunk_id: id,
        version_id: id,
        page: 7,
        section: "Redes",
        quote: "La unidad presenta el diseño seguro de redes.",
      },
    ],
  }
  const fetchMock = vi
    .fn()
    .mockImplementation(async (url: string) => {
      if (url.endsWith("/chat")) {
        answered = true
        return { ok: true, json: async () => answer }
      }
      if (url.endsWith("/source"))
        return {
          ok: true,
          json: async () => ({
            url: "https://example.test/private.pdf?token=test",
          }),
        }
      if (url.endsWith(`/conversations/${id}`))
        return {
          ok: true,
          json: async () => [
            { id, prompt: "¿Qué presenta la unidad?", response: answer },
          ],
        }
      return {
        ok: true,
        json: async () =>
          answered ? [{ id, created_at: "2027-01-01T00:00:00Z" }] : [],
      }
    })
  vi.stubGlobal("fetch", fetchMock)
  const open = vi.spyOn(window, "open").mockImplementation(() => null)
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  render(
    <QueryClientProvider client={client}>
      <Assistant institution={id} token="test-token" selected={[id]} aiReady />
    </QueryClientProvider>
  )
  fireEvent.change(
    screen.getByLabelText("Consulta sobre las fuentes seleccionadas"),
    { target: { value: "¿Qué presenta la unidad?" } }
  )
  fireEvent.click(screen.getByRole("button", { name: "Consultar" }))
  expect(await screen.findByText("Borrador con respaldo.")).toBeTruthy()
  expect(fetchMock).toHaveBeenCalledWith(
    expect.stringContaining("/chat"),
    expect.objectContaining({
      method: "POST",
      body: JSON.stringify({
        prompt: "¿Qué presenta la unidad?",
        version_ids: [id],
        conversation_id: null,
      }),
    })
  )
  fireEvent.click(screen.getByRole("button", { name: "Página 7 · Redes" }))
  await waitFor(() =>
    expect(open).toHaveBeenCalledWith(
      "https://example.test/private.pdf?token=test#page=7",
      "_blank",
      "noopener,noreferrer"
    )
  )
  open.mockRestore()
})

test("answers without evidence show abstention without fabricated text or pages", () => {
  render(
    <AnswerView
      answer={{
        supported: false,
        answer: "",
        kind: "ai_suggestion",
        citations: [],
      }}
      institution={id}
      token="test-token"
    />
  )
  expect(
    screen.getByText(
      "No hay evidencia suficiente en las fuentes autorizadas para responder."
    )
  ).toBeTruthy()
  expect(screen.queryByRole("button")).toBeNull()
})

test("unconfigured AI disables requests instead of pretending to answer", () => {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({ ok: true, json: async () => [] })
  )
  render(
    <QueryClientProvider client={client}>
      <Assistant
        institution={id}
        token="test-token"
        selected={[id]}
        aiReady={false}
      />
    </QueryClientProvider>
  )
  expect(
    (screen.getByRole("button", { name: "Consultar" }) as HTMLButtonElement)
      .disabled
  ).toBe(true)
  expect(
    screen.getByText("La asistencia de IA todavía no está disponible.")
  ).toBeTruthy()
})
