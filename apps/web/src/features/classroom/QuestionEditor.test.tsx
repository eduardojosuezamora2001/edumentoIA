import { cleanup, fireEvent, render, screen, within } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { afterEach, expect, it, vi } from "vitest"
import i18n from "../../i18n/config"
import { QuestionEditor } from "./QuestionEditor"

afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals() })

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
  fireEvent.click(within(media).getByRole("button", { name: "Quitar" }))
  expect(media.querySelector(tag)).toBeNull()
  expect(revoke).toHaveBeenCalledWith("blob:question-image")
})
