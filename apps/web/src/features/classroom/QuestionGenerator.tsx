import { PendingButton } from "../../components/PendingButton"
import { useState, type FormEvent } from "react"
import { useSearchParams } from "react-router-dom"
import { useMutation, useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { api } from "../../services/http"
import {
  citationSchema,
  groupReferences,
  openSource,
} from "../../services/curriculum"
import { control, panel, pathFor, questionSchema, send } from "../../services/classroom"
import { QuestionEditor } from "./QuestionEditor"

const generationSchema = z.object({
  id: z.guid(),
  status: z.string(),
  error_code: z.string().nullable(),
  attempts: z.number(),
  results: z.array(
    z.object({
      content: questionSchema.shape.content,
      sources: z.array(citationSchema),
    })
  ),
})

export function QuestionGenerator({
  institution,
  group,
  token,
  available,
}: {
  institution: string
  group: string
  token: string
  available: boolean
}) {
  const { t, i18n } = useTranslation("classroom")
  const [params, setParams] = useSearchParams()
  const candidate = params.get("generation") ?? ""
  const jobId = z.guid().safeParse(candidate).success ? candidate : ""
  const [selected, setSelected] = useState<string[]>([])
  const [review, setReview] = useState<number | null>(null)
  const [sourceError, setSourceError] = useState(false)
  const base = `${pathFor(institution)}/classrooms/${group}/question-generations`
  const references = useQuery({
    queryKey: ["curriculum-references", institution, group, token],
    queryFn: () => groupReferences(institution, group, token),
    enabled: available,
  })
  const job = useQuery({
    queryKey: ["generation", institution, group, jobId],
    queryFn: () => api(`${base}/${jobId}`, token, generationSchema),
    enabled: !!jobId,
    refetchInterval: (query) =>
      ["queued", "running"].includes(query.state.data?.status ?? "queued")
        ? 2000
        : false,
  })
  const generate = useMutation({
    mutationFn: (body: unknown) => send(base, token, generationSchema, body),
    onSuccess: (data) => {
      setReview(null)
      const next = new URLSearchParams(params)
      next.set("generation", data.id)
      setParams(next)
    },
  })
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    generate.mutate({
      request_id: crypto.randomUUID(),
      version_ids: selected,
      topic: String(data.get("topic")),
      kind: String(data.get("kind")),
      count: Number(data.get("count")),
      difficulty: String(data.get("difficulty")),
      language: i18n.resolvedLanguage === "en" ? "en" : "es-CR",
    })
  }
  const busy =
    generate.isPending || ["queued", "running"].includes(job.data?.status ?? "")
  return (
    <section className={panel} aria-labelledby="question-generator-title">
      <h2 id="question-generator-title" className="text-lg font-medium">
        {t("ai")}
      </h2>
      <p className="text-sm text-muted-foreground">
        {t("generationReviewNotice")}
      </p>
      {!available ? (
        <p role="status">{t("aiUnavailable")}</p>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-4">
          <fieldset className="flex flex-col gap-2">
            <legend>{t("sourceVersions")}</legend>
            {[...new Map(references.data?.map((item) => [item.version_id, item])).values()].map((item) => (
              <label className="flex min-h-11 items-center gap-2" key={item.version_id}>
                <input
                  type="checkbox"
                  checked={selected.includes(item.version_id)}
                  onChange={(event) => setSelected(
                    event.target.checked
                      ? [...selected, item.version_id].slice(0, 10)
                      : selected.filter((id) => id !== item.version_id)
                  )}
                />
                {item.document_title} · v{item.version_number}
              </label>
            ))}
          </fieldset>
          {references.isPending && <p role="status">{t("loading")}</p>}
          {references.isError && <p role="alert">{t("requestError")}</p>}
          {references.data?.length === 0 && <p>{t("noPublishedSources")}</p>}
          <label>
            {t("generationTopic")}
            <textarea
              className={control}
              name="topic"
              required
              minLength={3}
              maxLength={2000}
            />
          </label>
          <div className="grid gap-4 sm:grid-cols-3">
            <label>
              {t("type")}
              <select className={control} name="kind">
                {["single", "multiple", "matching", "short", "essay"].map(
                  (kind) => (
                    <option key={kind} value={kind}>
                      {t(kind)}
                    </option>
                  )
                )}
              </select>
            </label>
            <label>
              {t("difficulty")}
              <select
                className={control}
                name="difficulty"
                defaultValue="medium"
              >
                {["easy", "medium", "hard"].map((value) => (
                  <option key={value} value={value}>
                    {t(value)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("questionCount")}
              <input
                className={control}
                name="count"
                type="number"
                min={1}
                max={5}
                defaultValue={3}
                required
              />
            </label>
          </div>
          <PendingButton pending={busy} type="submit" disabled={busy || selected.length === 0}>
            {t(busy ? "generatingQuestions" : "generateQuestions")}
          </PendingButton>
        </form>
      )}
      {job.data && <p role="status" className={job.data.status === "failed" ? "text-destructive" : undefined}>{t(`generation_${job.data.status}`)}</p>}
      {job.data?.status === "failed" && (
        <p role="alert">
          {t(
            job.data.error_code === "insufficient_evidence"
              ? "generationNoEvidence"
              : "generationFailed"
          )}
        </p>
      )}
      {job.data?.results.map((result, index) => (
        <article
          key={index}
          className="flex flex-col gap-3 border-t border-border pt-4"
        >
          <h3 className="font-medium">{result.content.prompt}</h3>
          <ul className="flex flex-col gap-2">
            {result.sources.map((citation) => (
              <li key={citation.chunk_id}>
                <blockquote className="text-sm">{citation.quote}</blockquote>
                <Button
                  variant="link"
                  onClick={() =>
                    void openSource(
                      institution,
                      token,
                      citation.version_id,
                      citation.page
                    ).catch(() => setSourceError(true))
                  }
                >
                  {citation.document_title} · v{citation.version_number} ·{" "}
                  {t("sourcePage", { count: citation.page })}
                </Button>
              </li>
            ))}
          </ul>
          <Button variant="outline" onClick={() => setReview(index)}>
            {t("reviewGeneratedQuestion")}
          </Button>
        </article>
      ))}
      {review !== null && job.data?.results[review] && (
        <QuestionEditor
          key={`${jobId}:${review}`}
          institution={institution}
          group={group}
          token={token}
          edit={null}
          initial={{
            ...job.data.results[review].content,
            generation_job_id: jobId,
            generation_index: review,
          }}
          onDone={() => setReview(null)}
        />
      )}
      {(generate.isError ||
        job.isError ||
        sourceError) && <p role="alert">{t("requestError")}</p>}
    </section>
  )
}
