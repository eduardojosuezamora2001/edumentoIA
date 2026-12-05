import { useState } from "react"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { z } from "zod"
import { api } from "../../services/http"
import type { QuestionMedia } from "../../services/classroom"

const signedMedia = z.object({ url: z.url() })
const signedMediaBatch = z.object({ urls: z.record(z.string(), z.url()) })
const freshnessMs = 40_000

export function usePreviewMediaUrls(path: string | undefined, token: string, mediaIds: readonly string[]) {
  const ids = Array.from(new Set(mediaIds)).sort()
  const queryClient = useQueryClient()
  const queryKey = ["assessment-preview-media", path, token, ids] as const
  const query = useQuery({
    queryKey,
    enabled: !!path && !!token && ids.length > 0,
    queryFn: async ({ signal }) => {
      if (ids.length === 1) {
        const { url } = await api(`${path}/${ids[0]}`, token, signedMedia, { method: "POST", signal })
        return { [ids[0]!]: url }
      }
      const { urls } = await api(path!, token, signedMediaBatch, {
        method: "POST", body: JSON.stringify({ media_ids: ids }), signal,
      })
      return urls
    },
    staleTime: freshnessMs,
    gcTime: freshnessMs,
    refetchOnWindowFocus: false,
  })
  const usable = query.isSuccess && !(query.isStale && query.isFetching)
  return {
    urls: usable ? query.data : undefined,
    loading: !query.isError && (query.isPending || (!usable && query.isFetching)),
    retry: () => void query.refetch(),
    forget: () => queryClient.removeQueries({ queryKey, exact: true }),
  }
}

export function PreviewMedia({ media, url, loading, retry }: {
  media: QuestionMedia
  url?: string
  loading?: boolean
  retry?: () => void
}) {
  const { t } = useTranslation("classroom")
  const [failedUrl, setFailedUrl] = useState<string>()
  const failed = !!url && failedUrl === url
  return <figure className="mx-auto grid w-full min-w-0 max-w-6xl justify-items-center gap-2">
    {loading && !url ? <p role="status">{t("loading")}</p>
      : !url || failed ? <div className="grid justify-items-center gap-2">
        <p role="alert" className="text-sm text-destructive">{t("mediaError")}</p>
        {retry && <Button type="button" variant="outline" onClick={() => {
          setFailedUrl(undefined)
          retry()
        }}>{t("retry")}</Button>}
      </div>
      : media.kind === "image" ? <img src={url} alt={media.label} decoding="async"
        className="block h-auto w-full rounded-lg" onError={() => setFailedUrl(url)} />
      : media.kind === "video" ? <video controls playsInline preload="metadata" src={url}
        aria-label={media.label} className="block h-auto w-full rounded-lg" onError={() => setFailedUrl(url)} />
      : <audio controls preload="metadata" src={url}
        aria-label={media.label} className="w-full max-w-lg" onError={() => setFailedUrl(url)} />}
  </figure>
}
