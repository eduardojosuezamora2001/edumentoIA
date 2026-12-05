import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { afterEach, expect, test, vi } from "vitest"
import i18n from "../../i18n/config"
import { AttemptMedia } from "./QuestionNavigation"

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

test("leaving and returning to an audio question preserves the existing playback", async () => {
  await i18n.changeLanguage("en")
  const pause = vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(() => {})
  const play = vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue(undefined)
  const request = vi.fn(async (url: string) => Response.json(url.endsWith("/status")
    ? { remaining: 3 }
    : { url: "https://example.test/audio", remaining: 2 }))
  vi.stubGlobal("fetch", request)
  const client = new QueryClient()
  function player(active: boolean) {
    return <QueryClientProvider client={client}>
      <AttemptMedia active={active} token="student" path="/attempts/attempt/questions/question/media/audio"
        media={{ id: "audio", kind: "audio", label: "Listening", play_limit: 3 }} />
    </QueryClientProvider>
  }
  const view = render(player(true))
  fireEvent.click(screen.getByRole("button", { name: i18n.t("classroom:playAudio") }))
  const audio = await screen.findByLabelText("Listening")
  view.rerender(player(false))
  expect(pause).toHaveBeenCalledTimes(1)
  view.rerender(player(true))
  expect(screen.getByLabelText("Listening")).toBe(audio)
  fireEvent.click(screen.getByRole("button", { name: i18n.t("classroom:resumeAudio") }))
  expect(play).toHaveBeenCalledTimes(1)
  expect(request.mock.calls.filter(([url]) => url.includes("request_id="))).toHaveLength(1)
  view.unmount()
  client.clear()
})

test("30 independent attempts reuse one authorization per question across files and revisits", async () => {
  await i18n.changeLanguage("en")
  const ids = ["diagram", "illustration", "clip"]
  const urls = Object.fromEntries(ids.map(id => [id, `https://example.test/${id}`]))
  const request = vi.fn(async () => Response.json({ urls }))
  vi.stubGlobal("fetch", request)
  const client = new QueryClient()
  function cohort(round: number) {
    return <QueryClientProvider client={client}>
      {Array.from({ length: 30 }, (_, index) => {
        const path = `/institutions/school/attempts/${index}/questions/question/media`
        return <section key={index} aria-label={`Attempt ${index}`}>
          {ids.map(id => <AttemptMedia key={`${round}/${id}`} token={`student-${index}`}
            path={path} visualIds={ids}
            media={{ id, label: id, kind: id === "clip" ? "video" : "image", play_limit: 3 }} />)}
        </section>
      })}
    </QueryClientProvider>
  }
  function openAll() {
    for (const region of screen.getAllByRole("region")) {
      for (const button of within(region).getAllByRole("button")) fireEvent.click(button)
    }
  }
  const view = render(cohort(0))
  openAll()
  await waitFor(() => expect(screen.getAllByRole("img")).toHaveLength(60))
  expect(request).toHaveBeenCalledTimes(30)
  view.rerender(cohort(1))
  openAll()
  await waitFor(() => expect(screen.getAllByRole("img")).toHaveLength(60))
  expect(request).toHaveBeenCalledTimes(30)
  client.clear()
})
