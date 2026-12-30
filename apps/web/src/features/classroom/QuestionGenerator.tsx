import { PendingButton } from "../../components/PendingButton"
import { useState, type FormEvent } from "react"
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@workspace/ui/components/accordion"
import { useSearchParams } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { api, ApiError } from "../../services/http"
import { citationSchema, downloadClassroomPlanning, officialReferenceUrl, openSource } from "../../services/curriculum"
import { catalogItem, catalogRegulation, catalogSource, planningIndexPending } from "../academic/catalog-contract"
import { activitySchema, control, panel, pathFor, questionSchema, send, type Activity, type Question } from "../../services/classroom"
import { questionSection, questionSectionRank } from "./QuestionSections"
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
  activity_kind: z.enum(["exam", "quiz", "assignment", "project"]).nullish(),
  topic: z.string().optional(),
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

function SourceLoadError({ source, error, fetching, retry }: {
  source: "planning" | "guideline"
  error: Error
  fetching: boolean
  retry: () => void
}) {
  const { t } = useTranslation("classroom")
  const status = error instanceof ApiError ? error.status : undefined
  const label = t(source === "planning" ? "generationRetryPlanning" : "generationRetryGuideline")
  return <div className="grid justify-items-start gap-2">
    <p role="alert" className="text-sm text-destructive">
      {t(source === "planning" ? "generationPlanningLoadError" : "generationGuidelineLoadError")}
      {status === 401 && ` ${t("common:unauthorized")}`}
      {status === 403 && ` ${t("forbidden")}`}
    </p>
    <PendingButton type="button" variant="outline" size="sm" pending={fetching} onClick={retry}>{label}</PendingButton>
  </div>
}

function GeneratedDocumentDraft({ documentDraft, onSave, pending }: {
  documentDraft: { title: string; body: string }
  onSave: (title: string, body: string) => void
  pending: boolean
}) {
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
    <div className="flex flex-wrap gap-2">
      <PendingButton type="button" pending={pending} disabled={title.trim().length < 2 || !body.trim()}
        onClick={() => onSave(title.trim(), body.trim())}>{t("saveToTeacherActivities")}</PendingButton>
      <Button type="button" variant="outline" onClick={download} disabled={!title.trim() || !body.trim()}>
        {t("generationDownloadDocument")}
      </Button>
    </div>
  </div>
}

export function QuestionGenerator({
  institution,
  group,
  token,
  available,
  onActivitySaved,
}: {
  institution: string
  group: string
  token: string
  available: boolean
  onActivitySaved?: (activity: Activity) => void
}) {
  const { t, i18n } = useTranslation("classroom")
  const { t: academicT } = useTranslation("academic")
  const [params, setParams] = useSearchParams()
  const cache = useQueryClient()
  const previewId = params.get("generationPreview")
  const candidate = previewId ?? params.get("generation") ?? ""
  const jobId = z.guid().safeParse(candidate).success ? candidate : ""
  const [files, setFiles] = useState<File[]>([])
  const [review, setReview] = useState<number | null>(null)
  const [approved, setApproved] = useState<Record<string, Question>>({})
  const [sourceError, setSourceError] = useState(false)
  const [activityKind, setActivityKind] = useState("exam")
  const [outputFormat, setOutputFormat] = useState("questionnaire")
  const [questionSettings, setQuestionSettings] = useState(() =>
    ["single", "short", "essay", "multiple", "binary", "matching"].map(kind => ({
      kind, count: kind === "single" ? "3" : "0", points: "1",
    }))
  )
  const totalQuestions = questionSettings.reduce((total, row) => total + Number(row.count), 0)
  const totalPoints = questionSettings.reduce((total, row) =>
    total + Number(row.count) * Number(row.points), 0)
  const invalidDistribution = totalQuestions === 0 || totalPoints > 10000
    || questionSettings.some(row => {
      const count = Number(row.count)
      const points = Number(row.points)
      return !Number.isInteger(count) || count < 0 || count > 5
        || (count > 0 && (!Number.isInteger(points) || points < 1 || points > 1000))
    })
  const isExam = activityKind === "exam"
  const isQuestionnaire = outputFormat === "questionnaire"
  const base = `${pathFor(institution)}/classrooms/${group}/question-generations`
  const saveActivity = useMutation({
    mutationFn: ({ title, kind, questions, instructions }: {
      title: string; kind: string; questions: Question[]; instructions?: string
    }) => {
      const now = new Date()
      const ordered = [...questions].sort((a, b) =>
        questionSectionRank(questionSection(a.content)) - questionSectionRank(questionSection(b.content)),
      )
      const cents = ordered.reduce((sum, question) => sum + Math.round(Number(question.content.points) * 100), 0)
      return send(`${pathFor(institution)}/classrooms/${group}/activities?generation_id=${jobId}`,
        token, activitySchema, {
          title, kind, instructions,
          opens_at: now.toISOString(),
          closes_at: new Date(now.getTime() + 7 * 86_400_000).toISOString(),
          points: (cents / 100).toFixed(2),
          questions: ordered.map(question => ({ question_id: question.id, points: question.content.points })),
        })
    },
    onSuccess: async activity => {
      clearResult(jobId)
      await Promise.all([
        cache.invalidateQueries({ queryKey: ["generation-history", institution, group, token] }),
        cache.invalidateQueries({ queryKey: ["teacher-activities", institution] }),
        cache.invalidateQueries({ queryKey: ["classroom", institution, group] }),
      ])
      onActivitySaved?.(activity)
    },
  })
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
  const catalog = official.data?.catalog_item
  const subjectName = catalog?.name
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
  const history = useQuery({
    queryKey: ["generation-history", institution, group, token],
    queryFn: ({ signal }) => api(base, token, z.array(generationSchema.pick({
      id: true, status: true, topic: true,
    }).extend({ created_at: z.string() })), { signal }),
    enabled: available && !previewId,
    refetchInterval: query => query.state.data?.some(entry =>
      entry.status === "queued" || entry.status === "running") ? 2000 : false,
  })
  function clearResult(id: string) {
    setParams(current => {
      const next = new URLSearchParams(current)
      for (const key of ["generation", "generationPreview"]) {
        if (next.get(key) === id) next.delete(key)
      }
      return next
    }, { replace: true })
  }
  const discard = useMutation({
    mutationFn: (id: string) => send(`${base}/${id}`, token, z.object({ removed: z.boolean() }), undefined, "DELETE"),
    onSuccess: async (_, id) => {
      clearResult(id)
      await history.refetch()
    },
  })
  const regenerate = useMutation({
    mutationFn: (id: string) => send(`${base}/${id}/retry`, token, generationSchema, {}),
    onSuccess: async data => {
      cache.setQueryData(["generation", institution, group, data.id, token], data)
      setParams(current => {
        const next = new URLSearchParams(current)
        next.set("generation", data.id)
        return next
      }, { replace: true })
      await history.refetch()
    },
  })
  function openPreview(id: string | null) {
    saveActivity.reset()
    setReview(null)
    const next = new URLSearchParams(params)
    if (id) next.set("generationPreview", id)
    else next.delete("generationPreview")
    setParams(next)
  }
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
      void history.refetch()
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
        distribution: Object.fromEntries(questionSettings.filter(row => Number(row.count) > 0)
          .map(({ kind, count, points }) => [kind, { count: Number(count), points: Number(points) }])),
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
  const generationDisabled = busy || planning?.index_status !== "ready" || official.isError
    || guidelineUnavailable || (isQuestionnaire && invalidDistribution)
  const selectedIndex = review ?? job.data?.results.findIndex(result => "content" in result) ?? -1
  const reviewedResult = job.data?.results[selectedIndex]
  const generated = job.data?.status === "ready" ? job.data.results.flatMap((result, index) => {
    if (!("content" in result)) return []
    const saved = approved[`${jobId}:${index}`]
    return [{ id: saved?.id ?? `draft-${index}`, index, saved, content: saved?.content ?? result.content }]
  }) : []
  const generatedKind = job.data?.activity_kind
  const assessmentKind = generatedKind === "exam" || generatedKind === "quiz" ? generatedKind : "practice"
  const reviewKey = `${jobId}:${selectedIndex}`
  if (previewId) {
    const result = reviewedResult ?? job.data?.results[0]
    return <section className={panel}>
      <Button type="button" variant="outline" className="w-fit" disabled={saveActivity.isPending} onClick={() => openPreview(null)}>{t("backToResults")}</Button>
      <h2 className="text-lg font-medium">{job.data?.topic || t("preview")}</h2>
      {jobId && job.isPending && <p role="status">{t("loading")}</p>}
      {!jobId && <p role="alert">{t("requestError")}</p>}
      {job.isError && <p role="alert">{t("requestError")}</p>}
      {generated.length > 0 && <>
        <nav aria-label={t("questions")} className="flex flex-wrap gap-2">
          {generated.map((entry, position) => <Button key={entry.index} type="button" size="sm"
            variant={entry.index === selectedIndex ? "default" : "outline"}
            aria-pressed={entry.index === selectedIndex} onClick={() => setReview(entry.index)}>
            {position + 1}
          </Button>)}
        </nav>
        <div className="flex flex-wrap items-center gap-3">
        <PendingButton type="button" pending={saveActivity.isPending} disabled={generated.some(entry => !entry.saved)} onClick={() => {
          const questions = generated.flatMap(entry => entry.saved ? [entry.saved] : [])
          if (questions.length !== generated.length) return
          saveActivity.mutate({ kind: assessmentKind, title: job.data?.topic?.slice(0, 200) || t(assessmentKind), questions })
        }}>{t(assessmentKind === "practice" ? "savePracticeToTeacherActivities" : "saveToTeacherActivities")}</PendingButton>
        {generated.some(entry => !entry.saved) && <p className="text-sm text-muted-foreground">{t("generationApproveQuestions")}</p>}
        </div>
      </>}
      {reviewedResult && "content" in reviewedResult && (
        <QuestionEditor
          key={`${jobId}:${selectedIndex}:${approved[reviewKey]?.version ?? 0}`}
          institution={institution}
          group={group}
          token={token}
          edit={approved[reviewKey] ?? null}
          initial={{
            ...reviewedResult.content,
            generation_job_id: jobId,
            generation_index: selectedIndex,
          }}
          onSaved={question => setApproved(current => ({ ...current, [reviewKey]: question }))}
          onNext={generated.some(entry => entry.index > selectedIndex) ? () => {
            const next = generated.find(entry => entry.index > selectedIndex)
            if (next) setReview(next.index)
          } : undefined}
          onDone={() => openPreview(null)}
        />
      )}
      {result && "document" in result && <GeneratedDocumentDraft key={jobId} documentDraft={result.document}
        pending={saveActivity.isPending} onSave={(title, instructions) => {
          saveActivity.mutate({ kind: generatedKind ?? "material", title, instructions, questions: [] })
        }} />}
      {saveActivity.isError && <p role="alert">{t("requestError")}</p>}
      {result && result.sources.length > 0 && <details>
        <summary className="cursor-pointer">{t("generationSourcesLabel")}</summary>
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
      </details>}
      {sourceError && <p role="alert">{t("requestError")}</p>}
    </section>
  }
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
              : official.isError ? <SourceLoadError source="planning" error={official.error} fetching={official.isFetching} retry={() => void official.refetch()} />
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
                </> : <>
                  {catalog && <p className="text-sm font-medium">{catalog.name} · {catalog.code}</p>}
                  <p role="status">{t("generationPlanningMissing")}</p>
                </>}
          </section>
          {isExam && (guideline.isPending ? <p role="status">{t("loading")}</p>
            : guideline.isError ? <SourceLoadError source="guideline" error={guideline.error} fetching={guideline.isFetching} retry={() => void guideline.refetch()} />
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
            <div className="grid gap-3 sm:col-span-2">
              <Accordion className="rounded-md border px-3">
              {questionSettings.map(row => (
                <AccordionItem key={row.kind} value={row.kind}>
                  <AccordionTrigger>
                    <span className="flex flex-1 flex-wrap items-center justify-between gap-x-4 pr-3">
                      <span>{t(row.kind)}</span>
                      <span className="text-muted-foreground">
                        {t("generationTypeSummary", { count: Number(row.count), points: Number(row.points) })}
                      </span>
                    </span>
                  </AccordionTrigger>
                  <AccordionContent className="grid grid-cols-2 gap-3">
                  <label>
                    {t("generationTypeCount")}
                    <input className={control} type="number" min={0} max={5} step={1}
                      onBlur={event => {
                        if (event.currentTarget.value === "") {
                          setQuestionSettings(rows => rows.map(item =>
                            item.kind === row.kind ? { ...item, count: "0" } : item
                          ))
                        }
                      }}
                      value={row.count} onChange={event => {
                        const count = event.target.value.replace(/^0+(?=\d)/, "")
                        setQuestionSettings(rows => rows.map(item => item.kind === row.kind ? { ...item, count } : item))
                      }} />
                  </label>
                  <label>
                    {t("generationPointsPerQuestion")}
                    <input className={control} type="number" min={1} max={1000} step={1}
                      disabled={!Number(row.count)} value={row.points} onChange={event => {
                        const points = event.target.value.replace(/^0+(?=\d)/, "")
                        setQuestionSettings(rows => rows.map(item => item.kind === row.kind ? { ...item, points } : item))
                      }} />
                  </label>
                  </AccordionContent>
                </AccordionItem>
              ))}
              </Accordion>
              <p role="status" className="font-medium">
                {t("generationTotals", { questions: totalQuestions, points: totalPoints })}
              </p>
              {invalidDistribution && <p className="text-destructive">{t("generationDistributionInvalid")}</p>}
            </div>
          </div>}
          <PendingButton pending={busy} type="submit" disabled={generationDisabled}>
            {t(busy ? "generationWorking" : isQuestionnaire ? "generationCreateQuestionnaire" : "generationCreateDocument")}
          </PendingButton>
        </form>
      )}
      {job.data && <p role="status" className={job.data.status === "failed" ? "text-destructive" :
        ["queued", "running"].includes(job.data.status) ? "text-yellow-700 dark:text-yellow-300" : undefined}>{t(`generation_${job.data.status}`)}</p>}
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
              : job.data.error_code === "generation_source_unavailable"
              ? "generationSourceUnavailable"
              : job.data.error_code === "provider_unavailable"
              ? "generationProviderUnavailable"
              : job.data.error_code === "invalid_generation"
              ? "generationInvalidResult"
              : "generationFailed"
          )}
        </p>
      )}
      {available && <section className="grid gap-3">
        <h3 className="font-medium">{t("generationHistory")}</h3>
        {(history.isError || discard.isError || regenerate.isError) && <p role="alert">{t("requestError")}</p>}
        <ul className="grid gap-2">
          {history.data?.map(entry => <li key={entry.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border p-3">
            <div>
              <p>{entry.topic}</p>
              <p className="text-sm text-muted-foreground">
                {new Date(entry.created_at).toLocaleString(i18n.resolvedLanguage)} {"\u00b7"} <span className={
                  ["queued", "running"].includes(entry.status) ? "font-semibold text-yellow-700 dark:text-yellow-300" : undefined
                }>{t(`generation_${entry.status}`)}</span>
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              {entry.status === "ready" && <>
                <Button type="button" variant="outline" onClick={() => openPreview(entry.id)}>{t("preview")}</Button>
                <Button type="button" onClick={() => openPreview(entry.id)}>{t("saveToTeacherActivities")}</Button>
              </>}
              {entry.status === "failed" && <Button type="button" variant="outline"
                disabled={regenerate.isPending || discard.isPending}
                onClick={() => regenerate.mutate(entry.id)}>{t("generationRegenerate")}</Button>}
              {["ready", "failed"].includes(entry.status) && <Button type="button" variant="destructive"
                disabled={discard.isPending || regenerate.isPending} onClick={() => discard.mutate(entry.id)}>{t("generationDiscard")}</Button>}
            </div>
          </li>)}
        </ul>
      </section>}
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
