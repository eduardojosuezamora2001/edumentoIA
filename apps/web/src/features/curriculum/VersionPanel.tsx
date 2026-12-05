import { PendingButton } from "../../components/PendingButton"
import { StatusBadge } from "../../components/StatusBadge"
import { useActionConfirmation } from "../../components/WorkspaceUI"
import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { z } from "zod"
import { api, ApiError } from "../../services/http"
import { authenticatedFetch } from "../../services/authenticated-fetch"
import {
  input,
  itemSchema,
  openSource,
  panel,
  root,
  send,
  versionSchema,
  type Version,
} from "../../services/curriculum"

function Review({
  version,
  institution,
  token,
}: {
  version: Version
  institution: string
  token: string
}) {
  const { t } = useTranslation("curriculum")
  const confirmation = useActionConfirmation()
  const cache = useQueryClient()
  const [items, setItems] = useState(version.proposal.items)
  const [sourcePage, setSourcePage] = useState(1)
  const chunks = useQuery({
    queryKey: ["curriculum-chunks", version.id, sourcePage],
    queryFn: () =>
      api(
        `${root(institution)}/versions/${version.id}/chunks?page=${sourcePage}`,
        token,
        z.array(z.object({ id: z.guid(), text: z.string() }))
      ),
  })
  const save = useMutation({
    mutationFn: (decision: string) =>
      send(
        `${root(institution)}/versions/${version.id}/review`,
        token,
        versionSchema,
        { revision: version.revision, decision, proposal: { items } },
        "PUT"
      ),
    onSuccess: () =>
      cache.invalidateQueries({ queryKey: ["curriculum-version", version.id] }),
  })
  return (
    <section className="flex flex-col gap-4">
      <h3 className="font-medium">{t("proposal")}</h3>
      <label>
        {t("sourcePage")}
        <input
          className={input}
          type="number"
          min={1}
          max={Math.max(1, version.pages)}
          value={sourcePage}
          onChange={(event) =>
            setSourcePage(Math.max(1, Number(event.target.value)))
          }
        />
      </label>
      {chunks.data?.map((chunk) => (
        <details key={chunk.id}>
          <summary>{t("sourceExcerpt")}</summary>
          <p className="whitespace-pre-wrap">{chunk.text}</p>
          <Button
            variant="outline"
            disabled={items.length >= 100}
            onClick={() =>
              setItems((current) => [
                ...current,
                {
                  kind: "other",
                  label: chunk.text.slice(0, 100),
                  chunk_id: chunk.id,
                  quote: chunk.text.slice(0, 1500),
                },
              ])
            }
          >
            {t("addItem")}
          </Button>
        </details>
      ))}
      {chunks.isError && <p role="alert">{t("requestError")}</p>}
      {items.map((item, index) => (
        <fieldset
          key={item.chunk_id + index}
          className="flex flex-col gap-2 border-b border-border pb-4"
        >
          <legend>{t(item.kind)}</legend>
          <label>
            {t("itemKind")}
            <select
              className={input}
              value={item.kind}
              onChange={(event) =>
                setItems((current) =>
                  current.map((old, position) =>
                    position === index
                      ? {
                          ...old,
                          kind: itemSchema.shape.kind.parse(event.target.value),
                        }
                      : old
                  )
                )
              }
            >
              {itemSchema.shape.kind.options.map((kind) => (
                <option key={kind} value={kind}>
                  {t(kind)}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("label")}
            <textarea
              className={input}
              value={item.label}
              onChange={(event) =>
                setItems((current) =>
                  current.map((old, position) =>
                    position === index
                      ? { ...old, label: event.target.value }
                      : old
                  )
                )
              }
            />
          </label>
          <label>
            {t("quote")}
            <textarea
              className={input}
              value={item.quote}
              onChange={(event) =>
                setItems((current) =>
                  current.map((old, position) =>
                    position === index
                      ? { ...old, quote: event.target.value }
                      : old
                  )
                )
              }
            />
          </label>
          <Button
            variant="outline"
            onClick={() =>
              setItems((current) =>
                current.filter((_, position) => position !== index)
              )
            }
          >
            {t("remove")}
          </Button>
        </fieldset>
      ))}
      <div className="flex flex-wrap gap-3">
        {["edit", "approve", "reject"].map((decision) => (
          <PendingButton pending={save.isPending}
            key={decision}

            variant={decision === "approve" ? "success" : decision === "reject" ? "destructive" : "outline"}
            onClick={() => {
              if (decision === "edit") save.mutate(decision)
              else confirmation.ask(t("confirmReview"), () => save.mutate(decision), decision === "approve" ? "success" : true)
            }}
          >
            {t(decision)}
          </PendingButton>
        ))}
      </div>
      {save.isError && <p role="alert">{t("requestError")}</p>}
      {confirmation.dialog}
    </section>
  )
}

export function VersionPanel({
  institution,
  document,
  token,
  storageReady,
  selected,
  onSelect,
}: {
  institution: string
  document: string
  token: string
  storageReady: boolean
  selected: string[]
  onSelect: (ids: string[]) => void
}) {
  const { t } = useTranslation("curriculum")
  const confirmation = useActionConfirmation()
  const cache = useQueryClient()
  const [versionId, setVersionId] = useState<string>()
  const [sourceError, setSourceError] = useState(false)
  const versions = useQuery({
    queryKey: ["curriculum-versions", document],
    queryFn: () =>
      api(
        `${root(institution)}/documents/${document}/versions`,
        token,
        z.array(versionSchema)
      ),
  })
  const detail = useQuery({
    queryKey: ["curriculum-version", versionId],
    enabled: !!versionId,
    queryFn: () =>
      api(`${root(institution)}/versions/${versionId}`, token, versionSchema),
    refetchInterval: (query) =>
      ["uploaded", "processing"].includes(query.state.data?.status ?? "") ||
      ["queued", "running"].includes(query.state.data?.job?.status ?? "")
        ? 3000
        : false,
  })
  const upload = useMutation({
    mutationFn: async (file: File) => {
      if (file.size > 30 * 1024 * 1024) throw new Error("size")
      const response = await authenticatedFetch(
        `${root(institution)}/documents/${document}/versions`,
        token,
        {
          method: "POST",
          headers: {

            "Content-Type": "application/pdf",
          },
          body: file,
        }
      )
      if (!response.ok) throw new ApiError(response.status)
      return versionSchema.parse(await response.json())
    },
    onSuccess: async (item) => {
      setVersionId(item.id)
      await cache.invalidateQueries({
        queryKey: ["curriculum-versions", document],
      })
    },
  })
  const publish = useMutation({
    mutationFn: () =>
      send(
        `${root(institution)}/versions/${versionId}/publish`,
        token,
        versionSchema
      ),
    onSuccess: async () => {
      await cache.invalidateQueries({
        queryKey: ["curriculum-version", versionId],
      })
      await cache.invalidateQueries({
        queryKey: ["curriculum-versions", document],
      })
    },
  })
  const retry = useMutation({
    mutationFn: () =>
      send(
        `${root(institution)}/versions/${versionId}/retry`,
        token,
        z.object({ status: z.string() })
      ),
    onSuccess: () =>
      cache.invalidateQueries({ queryKey: ["curriculum-version", versionId] }),
  })
  const scopeReview = useMutation({
    mutationFn: () => send(
      `${root(institution)}/versions/${versionId}/scope-review`, token, z.object({ status: z.string() })
    ),
    onSuccess: () => cache.invalidateQueries({ queryKey: ["curriculum-version", versionId] }),
  })
  const scopeInventory = detail.data?.job?.metrics?.scope_review
  return (
    <section className={panel}>
      <h2 className="text-lg font-medium">{t("versions")}</h2>
      <label>
        {t("uploadPdf")}
        <input
          className="block min-h-11 w-full py-2"
          type="file"
          accept="application/pdf"
          disabled={!storageReady || upload.isPending}
          onChange={(event) => {
            const file = event.target.files?.[0]
            if (file) upload.mutate(file)
            event.target.value = ""
          }}
        />
      </label>
      {upload.isPending && <p role="status">{t("common:pendingActions.uploading")}</p>}
      {!storageReady && <p role="status">{t("storageUnavailable")}</p>}
      {versions.isPending ? (
        <p role="status">{t("loading")}</p>
      ) : versions.isError ? (
        <p role="alert">{t("requestError")}</p>
      ) : (
        <ul className="flex flex-wrap gap-3">
          {versions.data.map((version) => (
            <li key={version.id} className="flex items-center gap-2">
              <Button
                variant="outline"
                onClick={() => setVersionId(version.id)}
              >
                v{version.number} · {t(version.status)}
              </Button>
              {version.status === "published" && (
                <label className="flex min-h-11 items-center gap-2">
                  <input
                    type="checkbox"
                    checked={selected.includes(version.id)}
                    onChange={(event) =>
                      onSelect(
                        event.target.checked
                          ? [...selected, version.id].slice(0, 10)
                          : selected.filter((id) => id !== version.id)
                      )
                    }
                  />
                  {t("useSource")}
                </label>
              )}
            </li>
          ))}
        </ul>
      )}
      {detail.data && (
        <>
          <p>
            <StatusBadge status={detail.data.status}>{t(detail.data.status)}</StatusBadge> · {detail.data.pages} {t("pages")}
          </p>
          {detail.data.job && (
            <div role="status">
              <progress
                aria-label={t("processing")}
                max="100"
                value={detail.data.job.progress}
              />
              <p>
                {detail.data.job.progress}% ·{" "}
                {detail.data.job.error_code
                  ? t(detail.data.job.error_code, t("processingError"))
                  : t(detail.data.job.status, detail.data.job.status)}
              </p>
            </div>
          )}
          <Button
            variant="outline"
            onClick={() =>
              void openSource(institution, token, detail.data!.id).catch(() =>
                setSourceError(true)
              )
            }
          >
            {t("openSource")}
          </Button>
          {detail.data.review_allowed &&
            ["awaiting_review", "approved"].includes(detail.data.status) && (
              <Review
                key={`${detail.data.id}:${detail.data.revision}`}
                version={detail.data}
                institution={institution}
                token={token}
              />
            )}
          {detail.data.review_allowed && detail.data.status === "approved" && (
            <PendingButton pending={publish.isPending} pendingAction="publishing"

              onClick={() => {
                confirmation.ask(t("confirmPublish"), () => publish.mutate())
              }}
            >
              {t("publish")}
            </PendingButton>
          )}
          {detail.data.status === "failed" && (
            <PendingButton pending={retry.isPending} onClick={() => retry.mutate()}>
              {t("retry")}
            </PendingButton>
          )}
          {detail.data.scope_review_allowed &&
            ["approved", "published"].includes(detail.data.status) && !scopeInventory && (
              <PendingButton pending={scopeReview.isPending} type="button" variant="outline" disabled={scopeReview.isPending ||
                ["queued", "running"].includes(detail.data.job?.status ?? "")}
                onClick={() => scopeReview.mutate()}>{t("prepareScopeReview")}</PendingButton>
            )}
          {scopeInventory && (
            <details>
              <summary>{t("scopeInventory", { count: scopeInventory.chunks })}</summary>
              <ul className="max-h-72 overflow-y-auto">
                {scopeInventory.hints.map((hint) => <li key={hint.chunk_id} className="py-2 text-sm">
                  {t("page", { count: hint.page })} · {hint.section || t("sourceExcerpt")} · {t(`scope_status_${hint.state}`)}
                </li>)}
              </ul>
            </details>
          )}
        </>
      )}
      {(sourceError ||
        upload.isError ||
        publish.isError ||
        retry.isError ||
        scopeReview.isError ||
        detail.isError) && <p role="alert">{t("requestError")}</p>}
      {confirmation.dialog}
    </section>
  )
}
