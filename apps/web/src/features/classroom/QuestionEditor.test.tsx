import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { afterEach, expect, it, vi } from "vitest"
import i18n from "../../i18n/config"
import { QuestionEditor } from "./QuestionEditor"

afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals() })

it("loads saved images together when reopening a question", async () => {
  await i18n.changeLanguage("es-CR")
  const id = "fc873e9b-1694-f3f5-a074-6176d1556782"
  const other = "77014626-6798-4ec8-ab81-101a54e92c1d"
  const request = vi.fn().mockResolvedValue(Response.json({
    urls: { [id]: "https://example.test/a.png", [other]: "https://example.test/b.png" },
  }))
  vi.stubGlobal("fetch", request)
  render(<QueryClientProvider client={new QueryClient()}>
    <QuestionEditor institution={id} group={id} token={id} onDone={() => {}} edit={{
      id, version: 1, content: {
        kind: "short", prompt: "Describe la imagen", points: "2", state: "approved",
        subject_id: id, expected: [], options: [], pairs: {}, difficulty: "medium",
        feedback: "", objectives: [], media: [
          { id, kind: "image", label: "Imagen uno", play_limit: 3 },
          { id: other, kind: "image", label: "Imagen dos", play_limit: 3 },
        ],
      },
    }} />
  </QueryClientProvider>)
  expect((await screen.findByRole("img", { name: "Imagen uno" })).getAttribute("src")).toBe("https://example.test/a.png")
  expect((await screen.findByRole("img", { name: "Imagen dos" })).getAttribute("src")).toBe("https://example.test/b.png")
  expect(request).toHaveBeenCalledTimes(1)
  expect(request).toHaveBeenCalledWith(expect.stringContaining(`/questions/${id}/media`),
    expect.objectContaining({ body: JSON.stringify({ media_ids: [id, other].sort() }) }))
})

it.each([
  { kind: "image", filename: "diagrama.png", mime: "image/png", tag: "img" },
  { kind: "video", filename: "leccion.mp4", mime: "video/mp4", tag: "video" },
])("shows an uploaded $kind at full width and revokes the preview when removed", async ({ kind, filename, mime, tag }) => {
  await i18n.changeLanguage("es-CR")
  const id = "fc873e9b-1694-f3f5-a074-6176d1556782"
  const revoke = vi.fn()
  vi.stubGlobal("URL", class extends URL {
    static createObjectURL = () => "blob:question-image"
    static revokeObjectURL = revoke
  })
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ id, kind })))
  const { container } = render(<QueryClientProvider client={new QueryClient()}>
    <QuestionEditor institution={id} group={id} token={id} edit={null} onDone={() => {}} />
  </QueryClientProvider>)
  fireEvent.change(container.querySelector('input[type="file"]')!, {
    target: { files: [new File(["media"], filename, { type: mime })] },
  })
  const preview = kind === "image"
    ? await screen.findByRole("img", { name: filename })
    : await screen.findByLabelText(filename)
  expect(preview.tagName.toLowerCase()).toBe(tag)
  expect(preview.getAttribute("src")).toBe("blob:question-image")
  expect(preview.classList.contains("w-full")).toBe(true)
  expect(preview.classList.contains("h-auto")).toBe(true)
  const media = screen.getByRole("group", { name: "Fotos, video y audio" })
  expect(within(media).queryByRole("button", { name: "Agregar foto, video o audio" })).toBeNull()
  const fileInput = media.querySelector<HTMLInputElement>('input[type="file"]')!
  vi.spyOn(fileInput, "click").mockImplementation(() => {})
  for (const [label, accept] of [
    ["Agregar foto", "image/png,image/jpeg"],
    ["Agregar video", "video/mp4"],
    ["Agregar audio", "audio/mpeg,audio/wav"],
  ] as const) {
    const button = within(media).getByRole("button", { name: label })
    expect(preview.compareDocumentPosition(button) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    fireEvent.click(button)
    expect(fileInput.accept).toBe(accept)
  }
  const remove = within(media).getByRole("button", { name: `Eliminar ${filename}` })
  fireEvent.click(remove)
  let dialog = await screen.findByRole("alertdialog")
  expect(dialog.textContent).toContain(filename)
  fireEvent.click(within(dialog).getByRole("button", { name: "Cancelar" }))
  await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull())
  expect(media.querySelector(tag)).toBe(preview)
  expect(revoke).not.toHaveBeenCalled()
  fireEvent.click(remove)
  dialog = await screen.findByRole("alertdialog")
  fireEvent.click(within(dialog).getByRole("button", { name: "Eliminar archivo" }))
  expect(media.querySelector(tag)).toBeNull()
  expect(revoke).toHaveBeenCalledWith("blob:question-image")
  expect(within(media).getByRole("button", { name: "Agregar foto, video o audio" })).toBeTruthy()
})
