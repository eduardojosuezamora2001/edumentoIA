import { PendingButton } from "../../components/PendingButton"
import { useState, type FormEvent } from "react"
import { useSearchParams } from "react-router-dom"
import { useMutation, useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { api, ApiError } from "../../services/http"
import { citationSchema, downloadClassroomPlanning, officialReferenceUrl, openSource } from "../../services/curriculum"
import { catalogItem, catalogRegulation, catalogSource, planningIndexPending } from "../academic/catalog-contract"
import { control, panel, pathFor, questionSchema, send } from "../../services/classroom"
import { QuestionEditor } from "./QuestionEditor"
import { encodeGenerationPdf, GenerationPdfDropzone } from "./GenerationPdfDropzone"

const generationSources = z.array(citationSchema.extend({
  source_kind: z.enum(["planning", "guideline", "supplement"]).optional(),
}))
const generationSchema = z.object({
  id: z.guid(),
  status: z.string(),
  error_code: z.string().nullable(),
  attempts: z.number(),
  results: z.array(z.union([
    z.object({
      content: questionSchema.shape.content,
      sources: generationSources,
    }),
    z.object({
      document: z.object({ title: z.string(), body: z.string() }),
      sources: generationSources,
    }),
  ])),
})
const guidelineInfoSchema = z.object({
  required: z.boolean(),
  guideline: z.object({
    id: z.guid(), number: z.number(), title: z.string(), source_url: z.url(),
    published_at: z.string(), size: z.number(),
  }).nullable(),
})
const signedUrlSchema = z.object({ url: z.url(), expires_in: z.number() })

function GeneratedDocumentDraft({ documentDraft }: { documentDraft: { title: string; body: string } }) {
  const { t } = useTranslation("classroom")
  const [title, setTitle] = useState(documentDraft.title)
  const [body, setBody] = useState(documentDraft.body)

  function download() {
    const filename = title.trim().replace(/[^\p{L}\p{N}._-]+/gu, "-").slice(0, 100)
    const file = new Blob([`${title.trim()}\n\n${body.trim()}\n`], { type: "text/plain;charset=utf-8" })
    const url = URL.createObjectURL(file)
    const link = document.createElement("a")
    link.href = url
    link.download = `${filename || "actividad"}.txt`
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  return <div className="grid gap-3">
    <label>{t("title")}
      <input className={control} value={title} maxLength={200} onChange={event => setTitle(event.target.value)} />
    </label>
    <label>{t("generationDocumentBody")}
      <textarea className={control} value={body} rows={12} maxLength={12000} onChange={event => setBody(event.target.value)} />
    </label>
    <Button type="button" variant="outline" className="w-fit" onClick={download} disabled={!title.trim() || !body.trim()}>
      {t("generationDownloadDocument")}
    </Button>
  </div>
}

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
  const { t: academicT } = useTranslation("academic")
  const [params, setParams] = useSearchParams()
  const candidate = params.get("generation") ?? ""
  const jobId = z.guid().safeParse(candidate).success ? candidate : ""
  const [files, setFiles] = useState<File[]>([])
  const [review, setReview] = useState<number | null>(null)
  const [sourceError, setSourceError] = useState(false)
  const [activityKind, setActivityKind] = useState("exam")
  const [outputFormat, setOutputFormat] = useState("questionnaire")
  const isExam = activityKind === "exam"
  const isQuestionnaire = outputFormat === "questionnaire"
  const base = `${pathFor(institution)}/classrooms/${group}/question-generations`
  const planningPath = `${pathFor(institution)}/academic-catalog/classrooms/${group}/reference`
  const official = useQuery({
    queryKey: ["catalog-classroom-reference", institution, group, token],
    queryFn: ({ signal }) => api(planningPath, token, z.object({
      provisioned: z.boolean(),
      reference: catalogSource.nullable(),
      regulation: catalogRegulation.nullish(),
      catalog_item: catalogItem.nullish(),
    }), { signal }),
    enabled: available,
    refetchInterval: query => planningIndexPending(query.state.data?.regulation?.index_status) ? 5000 : false,
  })
  const planning = official.data?.regulation
  const subjectName = official.data?.catalog_item?.name
  const planningReference = officialReferenceUrl(planning?.evidence_ref)
  const downloadPlanning = useMutation({
    mutationFn: () => downloadClassroomPlanning(planningPath, token, official.data?.catalog_item?.code || planning?.title || "planeamiento"),
  })
  const guideline = useQuery({
    queryKey: ["classroom-exam-guideline", institution, group, token],
    queryFn: ({ signal }) => api(`${pathFor(institution)}/classrooms/${group}/exam-guideline`, token, guidelineInfoSchema, { signal }),
    enabled: available && isExam,
  })
  const publishedGuideline = guideline.data?.guideline
  const openGuideline = useMutation({
    mutationFn: () => api(`${pathFor(institution)}/classrooms/${group}/exam-guideline/source`, token, signedUrlSchema),
    onSuccess: result => window.open(result.url, "_blank", "noopener,noreferrer"),
  })
  const job = useQuery({
    queryKey: ["generation", institution, group, jobId, token],
    queryFn: ({ signal }) => api(`${base}/${jobId}`, token, generationSchema, { signal }),
    enabled: !!jobId,
    refetchInterval: (query) =>
      ["queued", "running"].includes(query.state.data?.status ?? "queued")
        ? 2000
        : false,
  })
  const generate = useMutation({
    mutationFn: async ({ files: selectedFiles, ...body }: {
      files: File[]; [key: string]: unknown
    }) => send(base + "/from-planning", token, generationSchema, {
      ...body,
      files: await Promise.all(selectedFiles.map(encodeGenerationPdf)),
    }),
    onSuccess: (data) => {
      setReview(null)
      setSourceError(false)
      setFiles([])
      const next = new URLSearchParams(params)
      next.set("generation", data.id)
      setParams(next)
    },
    onError: error => {
      if (error instanceof ApiError && error.status === 409) {
        void official.refetch()
        if (isExam) void guideline.refetch()
      }
    },
  })
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!planning || generationDisabled) return
    const data = new FormData(event.currentTarget)
    generate.mutate({
      request_id: crypto.randomUUID(),
      planning_id: planning.id,
      files,
      topic: String(data.get("topic")),
      activity_kind: activityKind,
      output_format: outputFormat,
      ...(isQuestionnaire && {
        count: Number(data.get("count")),
        difficulty: String(data.get("difficulty")),
      }),
      language: i18n.resolvedLanguage === "en" ? "en" : "es-CR",
    })
  }
  const busy =
    generate.isPending || (!!jobId && job.isPending)
    || ["queued", "running"].includes(job.data?.status ?? "")
  const guidelineUnavailable = isExam && (guideline.isPending || guideline.isError
    || (guideline.data?.required === true && !publishedGuideline))
  const generationDisabled = busy || planning?.index_status !== "ready" || official.isError || guidelineUnavailable
  const reviewedResult = review === null ? undefined : job.data?.results[review]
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
          <div className="grid gap-4 sm:grid-cols-2">
            <label>
              {t("generationActivityType")}
              <select className={control} value={activityKind} onChange={event => setActivityKind(event.target.value)}>
                {(["exam", "quiz", "assignment", "project"] as const).map(kind => (
                  <option key={kind} value={kind}>{t(kind)}</option>
                ))}
              </select>
            </label>
            <label>
              {t("generationOutputFormat")}
              <select className={control} value={outputFormat} onChange={event => setOutputFormat(event.target.value)}>
                <option value="questionnaire">{t("generationQuestionnaire")}</option>
                <option value="document">{t("generationDocument")}</option>
              </select>
            </label>
          </div>
          <section className="grid gap-2 rounded-xl border bg-muted/30 p-4">
            <h3 className="font-semibold">{t("generationPlanningBase")}</h3>
            {official.isPending ? <p role="status">{t("loading")}</p>
              : official.isError ? <p role="alert">{t("requestError")}</p>
                : planning ? <>
                  <p className="font-medium wrap-anywhere">{subjectName && subjectName !== planning.title ? `${subjectName} · ` : ""}{planning.title} · v{planning.number}</p>
                  {planning.index_status !== "ready" && <p role="status" className="text-sm text-muted-foreground">{academicT(`planningIndex.${planning.index_status}`)}</p>}
                  {!planningReference && <p className="text-sm text-muted-foreground wrap-anywhere">{planning.evidence_ref}</p>}
                  <div className="flex flex-wrap items-center gap-2">
                    <PendingButton type="button" variant="outline" size="sm" pending={downloadPlanning.isPending} onClick={() => downloadPlanning.mutate()}>
                      {academicT("catalogDownloadPlanning")}
                    </PendingButton>
                    {planningReference && <a className="inline-flex min-h-9 items-center text-sm text-primary underline underline-offset-4" href={planningReference} target="_blank" rel="noreferrer">
                      {academicT("examGuidelineOpenOfficial")}
                    </a>}
                  </div>
                  {downloadPlanning.isError && <p role="alert" className="text-sm text-destructive">{t("requestError")}</p>}
                </> : <p>{t("generationPlanningMissing")}</p>}
          </section>
          {isExam && (guideline.isPending ? <p role="status">{t("loading")}</p>
            : guideline.isError ? <p role="alert">{t("requestError")}</p>
              : guideline.data?.required ? publishedGuideline ? <section className="grid gap-2 rounded-xl border border-primary/30 bg-primary/5 p-4">
                <h3 className="font-semibold">{academicT("examGuidelineTitle")}</h3>
                <p className="text-sm text-muted-foreground">{academicT("examGuidelineTeacherNotice")}</p>
                <p className="font-medium wrap-anywhere">{publishedGuideline.title} · v{publishedGuideline.number}</p>
                <div className="flex flex-wrap gap-2">
                  <Button type="button" variant="outline" size="sm" onClick={() => openGuideline.mutate()} disabled={openGuideline.isPending}>{academicT("examGuidelineDownload")}</Button>
                  <a className="inline-flex min-h-9 items-center text-sm text-primary underline underline-offset-4" href={publishedGuideline.source_url} target="_blank" rel="noreferrer">{academicT("examGuidelineOpenOfficial")}</a>
                </div>
                {openGuideline.isError && <p role="alert" className="text-sm text-destructive">{t("requestError")}</p>}
              </section> : <p role="alert" className="text-sm text-destructive">{academicT("examGuidelineMissingForGeneration")}</p> : null)}
          <GenerationPdfDropzone files={files} onChange={setFiles} disabled={generationDisabled} />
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
          {isQuestionnaire && <div className="grid gap-4 sm:grid-cols-2">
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
          </div>}
          <PendingButton pending={busy} type="submit" disabled={generationDisabled}>
            {t(busy ? "generationWorking" : isQuestionnaire ? "generationCreateQuestionnaire" : "generationCreateDocument")}
          </PendingButton>
        </form>
      )}
      {job.data && <p role="status" className={job.data.status === "failed" ? "text-destructive" : undefined}>{t(`generation_${job.data.status}`)}</p>}
      {job.data?.status === "failed" && (
        <p role="alert">
          {job.data.error_code === "planning_index_unavailable" ? academicT("planningIndex.unavailable") : t(
            job.data.error_code === "generation_pdf_unreadable"
              ? "generationPdfUnreadable"
              : job.data.error_code === "permission_denied"
              ? "generationPlanningChanged"
              : job.data.error_code === "insufficient_evidence"
              ? "generationNoEvidence"
              : job.data.error_code === "planning_scope_no_evidence"
              ? "generationNoGradeEvidence"
              : job.data.error_code === "exam_guideline_missing"
              ? "generationSourcesChanged"
              : "generationFailed"
          )}
        </p>
      )}
      {job.data?.results.map((result, index) => (
        <article
          key={`${jobId}:${index}`}
          className="flex flex-col gap-3 border-t border-border pt-4"
        >
          {"content" in result ? <h3 className="font-medium">{result.content.prompt}</h3>
            : <GeneratedDocumentDraft documentDraft={result.document} />}
          <ul className="flex flex-col gap-2">
            {result.sources.map((citation) => (
              <li key={citation.chunk_id}>
                <blockquote className="text-sm">{citation.quote}</blockquote>
                {citation.source_kind ? <p className="text-sm text-muted-foreground">
                  {citation.source_kind === "guideline" ? academicT("examGuidelineTitle") : t(citation.source_kind === "planning" ? "generationPlanningBase" : "generationSupplement")}
                  {" · "}{citation.document_title}{citation.version_number ? ` · v${citation.version_number}` : ""} · {t("sourcePage", { count: citation.page })}
                </p> : <Button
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
                </Button>}
              </li>
            ))}
          </ul>
          {"content" in result && <Button variant="outline" onClick={() => setReview(index)}>
            {t("reviewGeneratedQuestion")}
          </Button>}
        </article>
      ))}
      {review !== null && reviewedResult && "content" in reviewedResult && (
        <QuestionEditor
          key={`${jobId}:${review}`}
          institution={institution}
          group={group}
          token={token}
          edit={null}
          initial={{
            ...reviewedResult.content,
            generation_job_id: jobId,
            generation_index: review,
          }}
          onDone={() => setReview(null)}
        />
      )}
      {generate.isError ? <p role="alert">{t(generate.error instanceof ApiError
        ? generate.error.status === 409 ? "generationSourcesChanged"
          : generate.error.status === 413 ? "generationFileSizeError"
            : generate.error.status === 415 ? "generationFileTypeError" : "requestError"
        : "requestError")}</p> : null}
      {(job.isError || sourceError) && <p role="alert">{t(job.error instanceof ApiError && job.error.status === 409
        ? "generationPlanningChanged" : "requestError")}</p>}
    </section>
  )
}
