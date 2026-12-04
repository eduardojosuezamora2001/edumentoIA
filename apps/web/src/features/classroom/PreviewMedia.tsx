import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { z } from "zod"
import { send, type QuestionMedia } from "./api"

const signedMedia = z.object({ url: z.url() })

export function PreviewMedia({ media, path, token }: {
  media: QuestionMedia
  path: string
  token: string
}) {
  const { t } = useTranslation("classroom")
  const query = useQuery({
    queryKey: ["assessment-preview-media", path, token],
    queryFn: () => send(path, token, signedMedia),
    staleTime: 0,
    gcTime: 0,
    refetchOnWindowFocus: false,
  })

  return <figure className="mx-auto grid w-full min-w-0 max-w-6xl justify-items-center gap-2">
    {query.isPending ? <p role="status">{t("loading")}</p>
      : query.isError ? <div className="grid justify-items-center gap-2">
        <p role="alert" className="text-sm text-destructive">{t("mediaError")}</p>
        <Button type="button" variant="outline" onClick={() => void query.refetch()}>{t("retry")}</Button>
      </div>
      : media.kind === "image" ? <img src={query.data.url} alt={media.label}
        className="block h-auto w-full rounded-lg" />
      : media.kind === "video" ? <video controls playsInline preload="metadata" src={query.data.url}
        aria-label={media.label} className="block h-auto w-full rounded-lg" />
      : <audio controls preload="metadata" src={query.data.url}
        aria-label={media.label} className="w-full max-w-lg" />}
  </figure>
}
