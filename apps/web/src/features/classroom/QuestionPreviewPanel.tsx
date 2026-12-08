import type { FormEventHandler, ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { control, type Attempt } from "../../services/classroom"
import { MatchingQuestion, matchingAnswer } from "./MatchingBoard"
import { NumberNav, type QuestionResult } from "./QuestionNavigation"
import { navigationSections, questionSection } from "./QuestionSections"

type Question = Pick<Attempt["questions"][number], "id" | "prompt" | "points" | "kind" | "options" | "left" | "right">
export type PreviewAnswerValue = string | string[] | Record<string, string>

export function QuestionPreviewPanel({ questions, index, onSelect, onSubmit, result, children }: {
  questions: Question[]
  index: number
  onSelect: (position: number) => void
  onSubmit?: FormEventHandler<HTMLFormElement>
  result?: (position: number) => QuestionResult
  children: ReactNode
}) {
  const { t } = useTranslation("classroom")
  const question = questions[index]
  if (!question) return <p role="status">{t("previewNoQuestions")}</p>
  const body = <>
    <h3 className="font-semibold">{index + 1}. {question.prompt} ({question.points} {t("points")})</h3>
    {children}
  </>
  const layout = "grid min-w-0 gap-4 rounded-xl border bg-card p-4"
  return <>
    <NumberNav count={questions.length} current={index} select={onSelect}
      sections={navigationSections(questions.map(questionSection))} result={result} />
    {onSubmit ? <form onSubmit={onSubmit} className={layout}>{body}</form>
      : <section className={layout}>{body}</section>}
  </>
}

export function PreviewAnswer({ question, answer, onChange, pairResults }: {
  question: Question
  answer?: PreviewAnswerValue | null
  onChange?: (value: PreviewAnswerValue) => void
  pairResults?: Record<string, boolean>
}) {
  const { t } = useTranslation("classroom")
  if (question.kind === "matching") {
    return <MatchingQuestion left={question.left ?? []} right={question.right ?? []}
      value={matchingAnswer(answer ?? undefined)} pairResults={pairResults}
      onChange={pairs => onChange?.(pairs)} disabled={!onChange} />
  }
  if (question.kind === "short" || question.kind === "essay") {
    const value = typeof answer === "string" ? answer : ""
    return onChange
      ? <textarea aria-label={t("answer")} rows={question.kind === "short" ? 2 : 5}
        className={control} value={value} maxLength={5000} onChange={event => onChange(event.target.value)} />
      : <p className="whitespace-pre-wrap wrap-anywhere rounded-lg border bg-muted/30 p-3">
        {value.trim() ? value : t("students:guardianUnanswered")}
      </p>
  }
  const selected = Array.isArray(answer) ? answer : []
  return <fieldset className="grid gap-2 sm:grid-cols-2" disabled={!onChange}>
    <legend className="sr-only">{t("answer")}</legend>
    {question.options.map(option => {
      const checked = question.kind === "single" ? answer === option.id : selected.includes(option.id)
      return <label key={option.id} data-selected={checked}
        className="flex min-w-0 items-center gap-2 rounded-lg border p-3 data-[selected=true]:border-primary/50 data-[selected=true]:bg-primary/10">
        <input name="activity-preview-choice" type={question.kind === "single" ? "radio" : "checkbox"}
          checked={checked} onChange={event => onChange?.(question.kind === "single" ? option.id
            : event.target.checked ? [...selected, option.id] : selected.filter(id => id !== option.id))} />
        <span className="wrap-anywhere">{option.text}</span>
      </label>
    })}
  </fieldset>
}
