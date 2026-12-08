import { PendingButton } from "../../components/PendingButton"
import { useEffect, useRef, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { api, ApiError } from "../../services/http"
import type { QuestionMedia } from "../../services/classroom"

export type QuestionResult = "correct" | "incorrect" | "partial"
const resultVariant = { correct: "success", incorrect: "destructive", partial: "warning" } as const

export function NumberNav({
  count,
  current,
  select,
  status,
  answered,
  result,
  sections,
}: {
  count: number
  current: number
  select: (position: number) => void
  status?: (position: number) => "pending" | "ready"
  answered?: (position: number) => boolean
  result?: (position: number) => QuestionResult
  sections?: readonly { label: string; count: number }[]
}) {
  const { t } = useTranslation("classroom")
  function buttons(start: number, length: number) {
    return Array.from({ length }, (_, offset) => {
      const i = start + offset
      const complete = answered?.(i) ?? false
      const outcome = result?.(i)
      const draft = status?.(i)
      return (
        <Button
          type="button"
          key={i}
          size="sm"
          aria-current={current === i ? "step" : undefined}
          aria-label={t(outcome ? "reviewQuestionNumber" : complete ? "answeredQuestionNumber" : draft ? (draft === "pending" ? "pendingQuestionNumber" : "readyQuestionNumber") : "questionNumber", { number: i + 1, result: outcome ? t(`reviewResult_${outcome}`) : undefined })}
          variant={outcome ? resultVariant[outcome] : complete ? "success" : draft ? (draft === "pending" ? "warning" : "success") : current === i && !answered ? "default" : "outline"}
          className={(status || answered || result) && current === i ? "ring-2 ring-ring ring-offset-2 ring-offset-background" : undefined}
          onClick={() => select(i)}
        >
          {i + 1}
        </Button>
      )
    })
  }
  let start = 0
  return (
    <nav aria-label={t("questions")} className="flex flex-wrap gap-x-5 gap-y-3">
      {sections ? sections.map(({ label, count }, index) => {
        const group = buttons(start, count)
        start += count
        return (
          <div key={index} role="group" aria-label={t(label)} className="grid gap-2">
            <span className="text-sm font-medium">{t(label)}</span>
            <div className="flex flex-wrap gap-2">{group}</div>
          </div>
        )
      }) : buttons(0, count)}
    </nav>
  )
}

export function AttemptMedia({
  media,
  token,
  path,
  visualIds,
  active = true,
}: {
  media: QuestionMedia
  token: string
  path: string
  visualIds?: string[]
  active?: boolean
}) {
  const { t } = useTranslation("classroom")
  const audio = useRef<HTMLAudioElement>(null)
  const [playing, setPlaying] = useState(false)
  const [url, setUrl] = useState("")
  const cache = useQueryClient()
  const key = ["question-media-status", path, token]
  const status = useQuery({
    queryKey: key,
    enabled: active && media.kind === "audio",
    queryFn: () =>
      api(
        path + "/status",
        token,
        z.object({ remaining: z.number().nullable() })
      ),
  })
  useEffect(() => {
    if (!active) audio.current?.pause()
  }, [active])
  const visualKey = ["attempt-visual-media", token, path, visualIds]
  const requestId = useRef<string | null>(null)
  const open = useMutation({
    mutationFn: async () => {
      if (visualIds) {
        const { urls } = await cache.fetchQuery({
          queryKey: visualKey,
          queryFn: ({ signal }) => api(
            path,
            token,
            z.object({ urls: z.record(z.string(), z.url()) }),
            { method: "POST", body: JSON.stringify({ media_ids: visualIds }), signal },
          ),
          staleTime: 40_000,
          gcTime: 40_000,
          retry: false,
        })
        const url = urls[media.id]
        if (!url) throw new Error("Question media unavailable")
        return { url, remaining: null }
      }
      requestId.current ??= crypto.randomUUID()
      return api(
        `${path}?request_id=${requestId.current}`,
        token,
        z.object({ url: z.url(), remaining: z.number().nullable() }),
        { method: "POST" }
      )
    },
    onError: (error) => {
      if (error instanceof ApiError && error.status === 410)
        requestId.current = null
    },
    onSuccess: (result) => {
      requestId.current = null
      if (!visualIds) cache.setQueryData(key, { remaining: result.remaining })
      setUrl(result.url)
    },
  })
  const exhausted =
    status.data?.remaining === 0 ||
    (open.error instanceof ApiError &&
      open.error.detail === "Audio play limit reached")
  function resetVisual() {
    cache.removeQueries({ queryKey: visualKey, exact: true })
    setUrl("")
  }
  return (
    <div className="grid gap-2">
      <span className="text-sm font-medium">{media.label}</span>
      {!url && (
        <PendingButton pending={open.isPending}
          type="button"
          className="w-fit"
          variant="outline"
          disabled={open.isPending || exhausted}
          onClick={() => open.mutate()}
        >
          {t(media.kind === "audio" ? "playAudio" : "openMedia")}
        </PendingButton>
      )}
      {media.kind === "audio" &&
        (exhausted || status.data?.remaining != null) && (
          <span role="status">
            {t("playsLeft", {
              count: exhausted
                ? 0
                : (status.data?.remaining ?? media.play_limit),
            })}
          </span>
        )}
      {url &&
        (media.kind === "image" ? (
          <img
            src={url}
            alt={media.label}
            className="max-h-80 object-contain"
            onError={resetVisual}
          />
        ) : media.kind === "video" ? (
          <video controls preload="metadata" src={url} aria-label={media.label} onError={resetVisual} />
        ) : (
          <div>
            <audio
              ref={audio}
              autoPlay={active}
              src={url}
              aria-label={media.label}
              onPlay={(event) => {
                if (active) setPlaying(true)
                else event.currentTarget.pause()
              }}
              onPause={() => setPlaying(false)}
              onEnded={() => setUrl("")}
            />
            <Button
              type="button"
              variant="outline"
              onClick={() => {
                if (playing) audio.current?.pause()
                else void audio.current?.play().catch(() => setPlaying(false))
              }}
            >
              {t(playing ? "pauseAudio" : "resumeAudio")}
            </Button>
          </div>
        ))}
      {open.isError && !exhausted && <p role="alert">{t("requestError")}</p>}
    </div>
  )
}
