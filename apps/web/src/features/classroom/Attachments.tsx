import { useRef, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { z } from "zod"
import { authenticatedFetch } from "../../services/authenticated-fetch"
import { api, ApiError } from "../../services/http"
import { pathFor } from "../../services/classroom"

export function Attachments({
  institution,
  activity,
  token,
  upload,
  selected,
  onSelect,
}: {
  institution: string
  activity: string
  token: string
  upload: boolean
  selected?: string[]
  onSelect?: (ids: string[]) => void
}) {
  const { t } = useTranslation("classroom")
  const cache = useQueryClient()
  const [error, setError] = useState(false)
  const picker = useRef<HTMLInputElement>(null)
  const path = `${pathFor(institution)}/activities/${activity}/attachments`
  const filesKey = ["attachments", institution, activity, token] as const
  const files = useQuery({
    queryKey: filesKey,
    queryFn: ({ signal }) =>
      api(
        path,
        token,
        z.array(
          z.object({
            id: z.guid(),
            name: z.string(),
            size: z.number(),
            mine: z.boolean(),
            purpose: z.string(),
          })
        ), { signal }
      ),
  })
  const send = useMutation({
    mutationFn: async (file: File) => {
      if (file.size > 10 * 1024 * 1024) throw new Error("size")
      const response = await authenticatedFetch(
        `${path}?${new URLSearchParams({ name: file.name })}`,
        token,
        {
          method: "POST",
          headers: {

            "Content-Type": "application/octet-stream",
          },
          body: file,
        }
      )
      if (!response.ok) throw new ApiError(response.status)
    },
    onSuccess: () =>
      cache.invalidateQueries({ queryKey: filesKey }),
  })
  async function open(id: string) {
    try {
      const result = await api(
        `${path}/${id}/url`,
        token,
        z.object({ url: z.url() })
      )
      window.open(result.url, "_blank", "noopener,noreferrer")
      setError(false)
    } catch {
      setError(true)
    }
  }
  return (
    <section className="flex flex-col gap-2">
      <h3 className="font-medium">{t("attachments")}</h3>
      {upload && (
        <div className="flex flex-wrap items-center gap-3">
          <Button type="button" variant="outline" disabled={send.isPending} onClick={() => picker.current?.click()}>
            {t("addAttachment")}
          </Button>
          <span className="text-sm text-muted-foreground">{t("fileHint")}</span>
          <input
            ref={picker}
            type="file"
            accept="application/pdf,image/png,image/jpeg"
            disabled={send.isPending}
            hidden
            onChange={(event) => {
              const file = event.target.files?.[0]
              if (file) send.mutate(file)
              event.target.value = ""
            }}
          />
        </div>
      )}
      {send.isPending && <p role="status" className="text-sm">{t("common:pendingActions.uploading")}</p>}
      {files.data?.map((file) => (
        <div key={file.id} className="flex flex-wrap items-center gap-3">
          {onSelect && file.mine && file.purpose === "submission" && (
            <input
              aria-label={`${t("attachToSubmission")} ${file.name}`}
              type="checkbox"
              checked={selected?.includes(file.id) ?? false}
              onChange={(event) =>
                onSelect(
                  event.target.checked
                    ? [...(selected ?? []), file.id]
                    : (selected ?? []).filter((id) => id !== file.id)
                )
              }
            />
          )}
          <Button
            type="button"
            variant="outline"
            onClick={() => void open(file.id)}
          >
            {file.name}
          </Button>
          <span className="text-sm text-muted-foreground">
            {Math.ceil(file.size / 1024)} KB
          </span>
        </div>
      ))}
      {(error || send.isError || files.isError) && (
        <p role="alert">{t("fileError")}</p>
      )}
    </section>
  )
}
