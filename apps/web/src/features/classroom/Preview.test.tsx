import { cleanup, fireEvent, render, screen, within } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { afterEach, expect, it, vi } from "vitest"
import i18n from "../../i18n/config"
import { Preview } from "./Preview"

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

it("opens a preview dialog and checks the selected answer", async () => {
  await i18n.changeLanguage("es-CR")
  const id = "fc873e9b-1694-f3f5-a074-6176d1556782"
  const request = vi.fn().mockImplementation(async (url: string, options: RequestInit) =>
    url.endsWith("/check")
      ? Response.json({ status: JSON.parse(String(options.body)).answer === "b" ? "correct" : "incorrect" })
      : url.endsWith(`/media/${id}`)
        ? Response.json({ url: "https://example.test/diagrama.png" })
      : Response.json({ questions: [{
        id, kind: "single", prompt: "Seleccioná un sustantivo", points: "2",
        options: [{ id: "a", text: "Correr" }, { id: "b", text: "Biblioteca" }],
        media: [{ id, kind: "image", label: "Diagrama", play_limit: 3 }],
      }] }),
  )
  vi.stubGlobal("fetch", request)
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={queryClient}><Preview institution={id} activity={id} group={id} token={id} /></QueryClientProvider>)

  fireEvent.click(screen.getByRole("button", { name: "Previsualizar evaluación" }))
  const dialog = await screen.findByRole("dialog", { name: "Previsualizar evaluación" })
  const image = await within(dialog).findByRole("img", { name: "Diagrama" })
  expect(image.getAttribute("src")).toBe("https://example.test/diagrama.png")
  expect(image.classList.contains("w-full")).toBe(true)
  expect(within(dialog).queryByRole("button", { name: "Abrir archivo" })).toBeNull()
  const check = await within(dialog).findByRole("button", { name: "Comprobar respuesta" })
  expect(check).toHaveProperty("disabled", true)
  fireEvent.click(within(dialog).getByRole("radio", { name: "Correr" }))
  fireEvent.click(check)
  expect(await within(dialog).findByText("Respuesta incorrecta")).toBeTruthy()
  fireEvent.click(within(dialog).getByRole("radio", { name: "Biblioteca" }))
  fireEvent.click(check)
  expect(await within(dialog).findByText("Respuesta correcta")).toBeTruthy()
  expect(request).toHaveBeenCalledWith(expect.stringContaining(`/preview/questions/${id}/check`),
    expect.objectContaining({ method: "POST", body: '{"answer":"b"}' }))
  fireEvent.click(within(dialog).getByRole("button", { name: "Close" }))
  fireEvent.click(screen.getByRole("button", { name: "Previsualizar evaluación" }))
  expect(await screen.findByRole("img", { name: "Diagrama" })).toBeTruthy()
  expect(request.mock.calls.filter(([url]) => String(url).endsWith(`/media/${id}`))).toHaveLength(1)
})

it("identifies both ends of checked matches and clears the feedback when edited", async () => {
  await i18n.changeLanguage("es-CR")
  const id = "fc873e9b-1694-f3f5-a074-6176d1556782"
  vi.stubGlobal("fetch", vi.fn().mockImplementation(async (url: string) => url.endsWith("/check")
    ? Response.json({ status: "incorrect", pair_results: { escuela: true, estudiar: false } })
    : Response.json({ questions: [{
      id, kind: "matching", prompt: "Relacioná cada palabra", points: "2", options: [],
      left: ["escuela", "estudiar", "luminosa"], right: ["Sustantivo", "Verbo", "Adjetivo"],
    }] })))
  const queryClient = new QueryClient()
  render(<QueryClientProvider client={queryClient}><Preview institution={id} activity={id} group={id} token={id} /></QueryClientProvider>)
  fireEvent.click(screen.getByRole("button", { name: "Previsualizar evaluación" }))
  const dialog = within(await screen.findByRole("dialog"))
  fireEvent.click(await dialog.findByRole("button", { name: /escuela/ }))
  fireEvent.click(dialog.getByRole("button", { name: /Sustantivo/ }))
  fireEvent.click(dialog.getByRole("button", { name: /estudiar/ }))
  fireEvent.click(dialog.getByRole("button", { name: /Adjetivo/ }))
  fireEvent.click(dialog.getByRole("button", { name: "Comprobar respuesta" }))

  expect(await dialog.findAllByRole("button", { name: /Relación correcta/ })).toHaveLength(2)
  expect(dialog.getAllByRole("button", { name: /Relación incorrecta/ })).toHaveLength(2)
  expect(dialog.getByRole("button", { name: "3. luminosa" })).toBeTruthy()
  fireEvent.click(dialog.getByRole("button", { name: /estudiar/ }))
  fireEvent.click(dialog.getByRole("button", { name: /Verbo/ }))
  expect(dialog.queryByText("Relación incorrecta")).toBeNull()
})
