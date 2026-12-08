import { PendingButton } from "../../components/PendingButton"
import { useState, type FormEvent } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
import { z } from "zod"
import { api } from "../../services/http"
import { attemptSchema, pathFor, send, type Attempt } from "../../services/classroom"
import { PreviewMedia, usePreviewMediaUrls } from "./PreviewMedia"
import { PreviewAnswer, QuestionPreviewPanel, type PreviewAnswerValue } from "./QuestionPreviewPanel"

const resultSchema = z.object({
  status: z.enum(["correct", "incorrect", "manual"]),
  pair_results: z.record(z.string(), z.boolean()).optional(),
  feedback: z.string().optional(),
})
type Answer = PreviewAnswerValue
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
  return <QuestionPreviewPanel questions={questions} index={index} onSelect={setPosition} onSubmit={checkCurrent}>
      {current.media?.map(media => <PreviewMedia key={media.id} media={media}
        url={signed.urls?.[media.id]} loading={signed.loading} retry={signed.retry} />)}
      <PreviewAnswer question={current} answer={answer} onChange={setAnswer} pairResults={response?.result?.pair_results} />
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
  </QuestionPreviewPanel>
}
