import { PendingButton } from "../../components/PendingButton"
import { useState, type FormEvent } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
import { z } from "zod"
import { api } from "../../services/http"
import { attemptSchema, pathFor, send, type Attempt, type Question } from "../../services/classroom"
import { PreviewMedia, usePreviewMediaUrls } from "./PreviewMedia"
import { PreviewAnswer, QuestionPreviewPanel, type PreviewAnswerValue } from "./QuestionPreviewPanel"
import { questionSection, questionSectionRank } from "./QuestionSections"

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
        : <PreviewQuestions questions={data.data.questions} token={token}
          checkAnswer={(id, answer) => send(`${path}/questions/${id}/check`, token, resultSchema, { answer })}
          mediaPath={`${pathFor(institution)}/classrooms/${group}/questions`} />)}
    </DialogContent>
  </Dialog>
}

export function DraftPreview({ entries, token, mediaPath, onEdit }: {
  entries: { id: string; content: Question["content"] }[]
  token: string
  mediaPath: string
  onEdit: (id: string) => void
}) {
  const { t } = useTranslation("classroom")
  const [open, setOpen] = useState(false)
  const ordered = [...entries].sort((a, b) =>
    questionSectionRank(questionSection(a.content)) - questionSectionRank(questionSection(b.content)))
  const questions = ordered.map(({ id, content }) => ({
    id, prompt: content.prompt, points: content.points, kind: content.kind, options: content.options,
    media: content.media,
    left: content.matching_order?.categories ?? Object.keys(content.pairs).sort(),
    right: content.matching_order?.options ?? Object.values(content.pairs).sort(),
  }))
  return <Dialog open={open} onOpenChange={setOpen}>
    <DialogTrigger render={<Button type="button" variant="outline" />}>{t("preview")}</DialogTrigger>
    <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-4xl">
      <DialogHeader>
        <DialogTitle>{t("preview")}</DialogTitle>
        <DialogDescription>{t("previewCheckDescription")}</DialogDescription>
      </DialogHeader>
      <PreviewQuestions questions={questions} token={token} mediaPath={mediaPath}
        checkAnswer={async (id, answer) => {
          const content = entries.find(entry => entry.id === id)?.content
          if (!content) throw new Error("Missing draft question")
          return checkDraftAnswer(content, answer)
        }}
        onEdit={id => { setOpen(false); onEdit(id) }} />
    </DialogContent>
  </Dialog>
}

function checkDraftAnswer(content: Question["content"], answer: Answer): Result {
  const { kind, pairs, expected, feedback } = content
  if (kind === "essay" || kind === "short") return { status: "manual", feedback }
  let correct = false
  let pair_results: Result["pair_results"]
  if (kind === "matching" && typeof answer === "object" && !Array.isArray(answer)) {
    pair_results = Object.fromEntries(Object.entries(answer).filter(([key]) => Object.hasOwn(pairs, key))
      .map(([key, value]) => [key, pairs[key] === value]))
    correct = Object.keys(answer).length === Object.keys(pairs).length
      && Object.keys(pair_results).length === Object.keys(pairs).length && Object.values(pair_results).every(Boolean)
  } else if (kind === "multiple" && Array.isArray(answer)) {
    correct = answer.length === expected.length && new Set(answer).size === answer.length
      && answer.every(option => expected.includes(option))
  } else if (kind === "single") {
    correct = expected.length === 1 && expected[0] === answer
  }
  return { status: correct ? "correct" : "incorrect", pair_results, feedback }
}

function PreviewQuestions({ questions, checkAnswer, token, mediaPath, onEdit }: {
  questions: Attempt["questions"]
  checkAnswer: (id: string, answer: Answer) => Promise<Result>
  token: string
  mediaPath: string
  onEdit?: (id: string) => void
}) {
  const { t } = useTranslation("classroom")
  const [position, setPosition] = useState(0)
  const [responses, setResponses] = useState<Record<string, { answer: Answer; result?: Result }>>({})
  const index = Math.min(position, questions.length - 1)
  const question = questions[index]
  const signed = usePreviewMediaUrls(
    question?.media?.length ? `${mediaPath}/${question.id}/media` : undefined,
    token,
    question?.media?.map(item => item.id) ?? [],
  )
  const response = question ? responses[question.id] : undefined
  const check = useMutation({
    mutationFn: ({ id, answer }: { id: string; answer: Answer }) => checkAnswer(id, answer),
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
        {onEdit && <Button type="button" variant="outline" onClick={() => onEdit(current.id)}>{t("reviewGeneratedQuestion")}</Button>}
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
