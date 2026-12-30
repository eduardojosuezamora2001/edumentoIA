import { useId, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@workspace/ui/components/dialog"
import { Field, FieldLabel } from "@workspace/ui/components/field"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { FilterHeading, FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { api } from "../../services/http"
import { useAuth } from "../auth/provider"
import { PreviewAnswer, QuestionPreviewPanel } from "../classroom/QuestionPreviewPanel"
import type { QuestionResult } from "../classroom/QuestionNavigation"
import type { academicRecordSchema } from "./AcademicRecord"

const reviewSchema = z.object({
  answers: z.array(z.object({
    id: z.guid(), prompt: z.string(), kind: z.string(),
    options: z.array(z.object({ id: z.string(), text: z.string() })),
    left: z.array(z.string()).nullish(), right: z.array(z.string()).nullish(),
    answer: z.union([z.string(), z.array(z.string()), z.record(z.string(), z.string())]).nullable(),
    earned_points: z.string(), max_points: z.string(),
    feedback: z.string().nullish(),
  })),
  submission_text: z.string().nullable(),
})
type AcademicRecordData = z.infer<typeof academicRecordSchema>
type Grade = {
  activity_id: string
  activity_title: string
  group_id: string
  kind: string
  points?: string
  max_points?: string
  due_at?: string | null
  feedback?: string | null
  attempt_number?: number
}

function ReviewedQuestions({ answers }: { answers: z.infer<typeof reviewSchema>["answers"] }) {
  const { t, i18n } = useTranslation("classroom")
  const [index, setIndex] = useState(0)
  const questions = answers.map(row => ({
    ...row, points: row.max_points, left: row.left ?? undefined, right: row.right ?? undefined,
  }))
  const current = questions[index]
  if (!current) return null
  function result(position: number): QuestionResult {
    const question = questions[position]!
    const points = Number(question.earned_points)
    if (points >= Number(question.max_points)) return "correct"
    return points <= 0 ? "incorrect" : "partial"
  }
  const outcome = result(index)
  const tone = { correct: "text-success", incorrect: "text-destructive", partial: "text-warning" }[outcome]
  const number = new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 2 })
  return <QuestionPreviewPanel questions={questions} index={index} onSelect={setIndex} result={result}>
    <PreviewAnswer question={current} answer={current.answer} />
    <div className={`flex flex-wrap items-center gap-2 text-sm font-medium ${tone}`}>
      <span>{t(`reviewResult_${outcome}`)}</span>
      <span className="tabular-nums">· {number.format(Number(current.earned_points))} / {number.format(Number(current.max_points))}</span>
    </div>
    {current.feedback && <p className="whitespace-pre-wrap rounded-lg border p-3 text-sm">{current.feedback}</p>}
  </QuestionPreviewPanel>
}

export function GuardianGrades({ record, canViewGrades = true, allowAnswerReview = true }: {
  record: AcademicRecordData
  canViewGrades?: boolean
  allowAnswerReview?: boolean
}) {
  const { t, i18n } = useTranslation("students")
  const { session } = useAuth()
  const token = session?.user.id ?? ""
  const filterId = useId()
  const yearId = useId()
  const subjectId = useId()
  const [subject, setSubject] = useState("")
  const [kind, setKind] = useState("")
  const [year, setYear] = useState("")
  const [limit, setLimit] = useState(10)
  const [requestedPage, setPage] = useState(1)
  const [selected, select] = useState<Grade | null>(null)
  const grouped = new Map<string, Grade>(record.activities.map(activity => [activity.id, {
    activity_id: activity.id, activity_title: activity.title, group_id: activity.group_id,
    kind: activity.kind, due_at: activity.due_at,
  }]))
  const published = new Set<string>()
  for (const result of canViewGrades ? record.assessment_grades : []) {
    grouped.set(result.activity_id, { ...grouped.get(result.activity_id), ...result })
  }
  for (const grade of canViewGrades ? record.grades : []) {
    const result = grouped.get(grade.activity_id)
    if (published.has(grade.activity_id)) continue
    published.add(grade.activity_id)
    grouped.set(grade.activity_id, { ...result, ...grade, kind: grade.kind || result?.kind || "" })
  }
  const subjects = new Map(record.enrollments.map(row => [row.group_id, row.subject_name ?? row.group]))
  const subjectOptions = [...new Set(Array.from(grouped.values(), row => subjects.get(row.group_id)).filter((value): value is string => !!value))].sort()
  const kinds = [...new Set(Array.from(grouped.values(), row => row.kind).filter(Boolean))]
  const groupYears = new Map(record.enrollments.map(row => [row.group_id, String(row.year)]))
  const years = [...new Set(Array.from(grouped.values(), row => groupYears.get(row.group_id))
    .filter((value): value is string => !!value))].sort().reverse()
  const rows = Array.from(grouped.values()).filter(row =>
    (!kind || row.kind === kind) && (!year || groupYears.get(row.group_id) === year) &&
    (!subject || subjects.get(row.group_id) === subject))
  const totalPages = Math.max(1, Math.ceil(rows.length / limit))
  const page = Math.min(requestedPage, totalPages)
  const dates = new Intl.DateTimeFormat(i18n.language, { dateStyle: "medium", timeZone: "America/Costa_Rica" })
  const canReview = (row: Grade) => allowAnswerReview && canViewGrades && (row.attempt_number != null ||
    (row.points != null && (row.kind === "assignment" || row.kind === "project")))
  const showAnswers = !!selected && canReview(selected)
  const score = new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 2 })
  const percent = new Intl.NumberFormat(i18n.language, { style: "percent", maximumFractionDigits: 2 })
  const review = useQuery({
    queryKey: ["guardian-activity-review", record.institution_id, record.record_id, selected?.activity_id, selected?.attempt_number, token],
    enabled: showAnswers && !!token,
    gcTime: 0,
    queryFn: ({ signal }) => {
      const suffix = selected!.attempt_number == null ? "" : `?attempt_number=${selected!.attempt_number}`
      return api(
        `/institutions/${record.institution_id}/guardians/me/students/${record.record_id}/activities/${selected!.activity_id}/review${suffix}`,
        token, reviewSchema, { signal },
      )
    },
  })

  return <FilterLayout>
    <FilterHeading title={t("guardianEvaluations")} headingAs="h2" headingVisuallyHidden />
    <div className="flex flex-wrap gap-3">
      <Field className="w-auto">
        <FieldLabel htmlFor={yearId}>{t("academicSummary.academicYear")}</FieldLabel>
        <NativeSelect id={yearId} value={year} onChange={event => { setYear(event.target.value); setPage(1) }}>
          <NativeSelectOption value="">{t("academicSummary.allYears")}</NativeSelectOption>
          {years.map(value => <NativeSelectOption key={value} value={value}>{value}</NativeSelectOption>)}
        </NativeSelect>
      </Field>
      <Field className="w-auto">
        <FieldLabel htmlFor={subjectId}>{t("historySubject")}</FieldLabel>
        <NativeSelect id={subjectId} value={subject} onChange={event => { setSubject(event.target.value); setPage(1) }}>
          <NativeSelectOption value="">{t("activityAllSubjects")}</NativeSelectOption>
          {subjectOptions.map(value => <NativeSelectOption key={value} value={value}>{value}</NativeSelectOption>)}
        </NativeSelect>
      </Field>
      <Field className="w-auto">
        <FieldLabel htmlFor={filterId}>{t("gradeActivityType")}</FieldLabel>
        <NativeSelect id={filterId} value={kind} onChange={event => { setKind(event.target.value); setPage(1) }}>
          <NativeSelectOption value="">{t("gradeAllTypes")}</NativeSelectOption>
          {kinds.map(value => <NativeSelectOption key={value} value={value}>{t(`classroom:${value}`)}</NativeSelectOption>)}
        </NativeSelect>
      </Field>
    </div>
    <FilterPanel>
      <FilterResults filterKey={JSON.stringify([year, kind, subject])} limit={limit} page={page} loading={false}>
        {rows.length ? <ul className="divide-y">
          {rows.slice((page - 1) * limit, page * limit).map(row => (
            <li key={row.activity_id} className="flex flex-wrap items-center justify-between gap-3 p-4">
              <div className="grid gap-1">
                <p className="font-semibold">{row.activity_title}</p>
                <p className="text-sm text-muted-foreground">
                  {[row.kind && t(`classroom:${row.kind}`), subjects.get(row.group_id), groupYears.get(row.group_id),
                    row.attempt_number && `${t("classroom:attempt")} ${row.attempt_number}`].filter(Boolean).join(" · ")}
                </p>
                {row.due_at && <p className="text-sm text-muted-foreground">{t("activityDueDate")}: <time dateTime={row.due_at}>{dates.format(new Date(row.due_at))}</time></p>}
              </div>
              <div className="flex flex-wrap items-center gap-3">
                {canViewGrades && <div className="grid text-sm tabular-nums">
                  <span className="text-muted-foreground">{t("gradeEarned")}</span>
                  <strong>{row.points == null ? t("guardianGradePending") : <>{score.format(Number(row.points))} / {score.format(Number(row.max_points))}
                    {Number(row.max_points) > 0 ? ` · ${percent.format(Number(row.points) / Number(row.max_points))}` : ""}
                  </>}</strong>
                </div>}
                {canReview(row) || row.feedback ? (
                  <Button variant="outline" onClick={() => select(row)}>{t(canReview(row) ? "guardianViewAnswers" : "guardianFeedback")}</Button>
                ) : null}
              </div>
            </li>
          ))}
        </ul> : <p className="p-4">{t(kind || year || subject ? "activityNoMatches" : "recordEmpty")}</p>}
      </FilterResults>
      <FilterPagination limit={limit} page={page} totalPages={totalPages} loading={false}
        hasPrevious={page > 1} hasNext={page < totalPages}
        onLimitChange={value => { setLimit(value); setPage(1) }}
        previous={() => setPage(page - 1)} next={() => setPage(page + 1)} />
    </FilterPanel>
    <Dialog open={!!selected} onOpenChange={open => { if (!open) select(null) }}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-4xl">
        <DialogHeader>
          <DialogTitle>{t(showAnswers ? "guardianViewAnswers" : "guardianFeedback")}</DialogTitle>
          <DialogDescription>{selected?.activity_title}</DialogDescription>
        </DialogHeader>
        {selected?.feedback && <section className="grid gap-2 rounded-lg border bg-muted/40 p-3">
          <h3 className="font-semibold">{t("guardianFeedback")}</h3>
          <p className="whitespace-pre-wrap wrap-anywhere">{selected.feedback}</p>
        </section>}
        {showAnswers && (review.isPending ? <p role="status">{t("classroom:loading")}</p>
          : review.isError ? <p role="alert">{t("guardianAnswersUnavailable")}</p>
            : review.data.answers.length && selected ? <ReviewedQuestions key={selected.activity_id} answers={review.data.answers} />
              : <p className="whitespace-pre-wrap wrap-anywhere">{review.data.submission_text || t("guardianNoWrittenSubmission")}</p>)}
      </DialogContent>
    </Dialog>
  </FilterLayout>
}
