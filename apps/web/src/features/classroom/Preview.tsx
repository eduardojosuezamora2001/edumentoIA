import { PendingButton } from "../../components/PendingButton"
import { useState, type FormEvent } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
import { z } from "zod"
import { api } from "../../services/http"
import { attemptSchema, control, pathFor, send, type Attempt } from "../../services/classroom"
import { MatchingQuestion } from "./MatchingBoard"
import { NumberNav } from "./QuestionNavigation"
import { PreviewMedia, usePreviewMediaUrls } from "./PreviewMedia"
import { navigationSections, questionSection } from "./QuestionSections"

const resultSchema = z.object({
  status: z.enum(["correct", "incorrect", "manual"]),
  pair_results: z.record(z.string(), z.boolean()).optional(),
  feedback: z.string().optional(),
})
type Answer = string | string[] | Record<string, string>
type Result = z.infer<typeof resultSchema>

export function Preview({ institution, activity, group, token }: {
  institution: string
  group: string
  activity: string
  token: string
}) {
  const { t } = useTranslation("classroom")
  const [open, setOpen] = useState(false)
  const path = `${pathFor(institution)}/activities/${activity}/preview`
  const data = useQuery({
    queryKey: ["preview", institution, activity, token],
    enabled: open,
    queryFn: ({ signal }) => api(path, token, z.object({ questions: attemptSchema.shape.questions }), { signal }),
  })
  return <Dialog open={open} onOpenChange={setOpen}>
    <DialogTrigger render={<Button type="button" variant="outline" />}>{t("preview")}</DialogTrigger>
    <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-4xl">
      <DialogHeader>
        <DialogTitle>{t("preview")}</DialogTitle>
        <DialogDescription>{t("previewCheckDescription")}</DialogDescription>
      </DialogHeader>
      {open && (data.isPending ? <p role="status">{t("loading")}</p>
        : data.isError ? <p role="alert">{t("requestError")}</p>
        : <PreviewQuestions questions={data.data.questions} path={path} token={token}
          mediaPath={`${pathFor(institution)}/classrooms/${group}/questions`} />)}
    </DialogContent>
  </Dialog>
}

function PreviewQuestions({ questions, path, token, mediaPath }: {
  questions: Attempt["questions"]
  path: string
  token: string
  mediaPath: string
}) {
  const { t } = useTranslation("classroom")
  const [position, setPosition] = useState(0)
  const [responses, setResponses] = useState<Record<string, { answer: Answer; result?: Result }>>({})
  const index = Math.min(position, questions.length - 1)
  const question = questions[index]
  const signed = usePreviewMediaUrls(
    question ? `${mediaPath}/${question.id}/media` : undefined,
    token,
    question?.media?.map(item => item.id) ?? [],
  )
  const response = question ? responses[question.id] : undefined
  const check = useMutation({
    mutationFn: ({ id, answer }: { id: string; answer: Answer }) =>
      send(`${path}/questions/${id}/check`, token, resultSchema, { answer }),
    onSuccess: (result, { id, answer }) => {
      setResponses(current => current[id]?.answer === answer
        ? { ...current, [id]: { answer, result } } : current)
    },
  })
  if (!question) return <p role="status">{t("previewNoQuestions")}</p>
  const current = question
  const answer = response?.answer
  const hasAnswer = typeof answer === "string" ? !!answer.trim()
    : !!answer && Object.keys(answer).length > 0
  const checkCurrent = (event: FormEvent) => {
    event.preventDefault()
    if (hasAnswer && answer !== undefined) check.mutate({ id: current.id, answer })
  }
  const setAnswer = (value: Answer) => setResponses(old => ({ ...old, [current.id]: { answer: value } }))
  const selected = Array.isArray(answer) ? answer : []
  const textAnswer = typeof answer === "string" ? answer : ""
  return <>
    <NumberNav count={questions.length} current={index} select={setPosition}
      sections={navigationSections(questions.map(questionSection))} />
    <form onSubmit={checkCurrent} className="grid min-w-0 gap-4 rounded-xl border bg-card p-4">
      <h3 className="font-semibold">{index + 1}. {current.prompt} ({current.points})</h3>
      {current.media?.map(media => <PreviewMedia key={media.id} media={media}
        url={signed.urls?.[media.id]} loading={signed.loading} retry={signed.retry} />)}
      {current.kind === "matching"
        ? <MatchingQuestion left={current.left ?? []} right={current.right ?? []}
          value={answer && typeof answer === "object" && !Array.isArray(answer) ? answer : {}}
          pairResults={response?.result?.pair_results} onChange={setAnswer} />
        : current.kind === "short" || current.kind === "essay"
          ? <textarea aria-label={t("answer")} rows={current.kind === "short" ? 2 : 5} className={control}
            value={textAnswer} maxLength={5000} onChange={event => setAnswer(event.target.value)} />
          : <fieldset className="grid gap-2 sm:grid-cols-2">
            <legend className="sr-only">{t("answer")}</legend>
            {current.options.map(option => <label key={option.id} className="flex min-w-0 items-center gap-2 rounded-lg border p-3">
              <input name="activity-preview-choice" type={current.kind === "single" ? "radio" : "checkbox"}
                checked={current.kind === "single" ? answer === option.id : selected.includes(option.id)}
                onChange={event => setAnswer(current.kind === "single" ? option.id
                  : event.target.checked ? [...selected, option.id] : selected.filter(id => id !== option.id))} />
              <span className="wrap-anywhere">{option.text}</span>
            </label>)}
          </fieldset>}
      <div className="flex flex-wrap items-center gap-3">
        <PendingButton pending={check.isPending} pendingAction="checking" type="submit" disabled={!hasAnswer || check.isPending}>{t("previewCheckAnswer")}</PendingButton>
        {response?.result && <p role="status" className={response.result.status === "correct" ? "text-success" : response.result.status === "incorrect" ? "text-destructive" : "text-muted-foreground"}>
          {t(`previewResult_${response.result.status}`)}
        </p>}
        {check.isError && check.variables?.id === current.id && <p role="alert" className="text-destructive">{t("requestError")}</p>}
      </div>
      {response?.result?.feedback && (
        <div className="grid gap-1 rounded-lg border bg-muted/40 p-3 text-sm">
          <h4 className="font-semibold">{t("feedback")}</h4>
          <p className="whitespace-pre-wrap wrap-break-word">{response.result.feedback}</p>
        </div>
      )}
    </form>
  </>
}
