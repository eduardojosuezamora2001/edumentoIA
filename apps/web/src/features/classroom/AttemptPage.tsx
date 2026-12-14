import { MatchingQuestion, matchingAnswer } from "./MatchingBoard"
import { NumberNav, AttemptMedia } from "./QuestionNavigation"
import { navigationSections, questionSection } from "./QuestionSections"
import { useActionConfirmation } from "../../components/WorkspaceUI"
import { Fragment, useEffect, useRef, useState } from "react"
import { Link, Navigate, useLocation, useNavigate, useParams } from "react-router-dom"
import { isRouteAccessDenied } from "../../routes/workspace-access"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { PendingButton } from "../../components/PendingButton"
import { useTranslation } from "react-i18next"
import { Button, buttonVariants } from "@workspace/ui/components/button"
import { z } from "zod"
import { useAuth } from "../auth/provider"
import { api, ApiError } from "../../services/http"
import { useExamSignals } from "../insights/useExamSignals"
import {
  accessSchema,
  attemptSchema,
  control,
  panel,
  pathFor,
  send,
  type Attempt,
} from "../../services/classroom"

function AttemptForm({
  initial,
  institution,
  group,
  token,
  teacher,
}: {
  initial: Attempt
  institution: string
  group: string
  token: string
  teacher: boolean
}) {
  const { t } = useTranslation("classroom")
  const confirmation = useActionConfirmation()
  const [current, setCurrent] = useState(initial)
  const [position, setPosition] = useState(0)
  const [visited, setVisited] = useState([0])
  const cache = useQueryClient()
  const navigate = useNavigate()
  const [answers, setAnswers] = useState(initial.answers)
  const [dirty, setDirty] = useState(false)
  const [saving, setSaving] = useState(false)
  const [submittingAttempt, setSubmittingAttempt] = useState(false)
  const [error, setError] = useState(false)
  const busy = useRef(false)
  const serial = useRef(0)
  const [remaining, setRemaining] = useState(() =>
    Math.max(
      0,
      Math.ceil(
        (Date.parse(initial.expires_at) - Date.parse(initial.server_time)) /
          1000
      )
    )
  )
  const [offset] = useState(() => Date.parse(initial.server_time) - Date.now())
  const base = `${pathFor(institution)}/attempts/${initial.id}`
  const reportSignal = useExamSignals(
    institution,
    initial.id,
    token,
    !teacher && current.status === "in_progress"
  )
  async function persist(submit = false) {
    if (busy.current || current.status !== "in_progress") return
    busy.current = true
    setSaving(true)
    setSubmittingAttempt(submit)
    setError(false)
    const sentSerial = serial.current
    try {
      const next = await send(
        `${base}/${submit ? "submit" : "answers"}`,
        token,
        attemptSchema,
        { revision: current.revision, answers },
        submit ? "POST" : "PUT"
      )
      setCurrent(next)
      if (sentSerial === serial.current) setDirty(false)
      if (next.status !== "in_progress") {
        setAnswers(next.answers)
        setDirty(false)
        if (!teacher && submit) {
          cache.setQueryData(["attempt", next.id, token], next)
          void cache.invalidateQueries({ queryKey: ["classroom", institution, group] })
          void cache.invalidateQueries({ queryKey: ["activity-attempts", institution] })
          navigate(`${pathFor(institution)}/classrooms/${group}`, { replace: true })
        }
      }
    } catch (reason) {
      reportSignal(
        "autosave_failed",
        reason instanceof ApiError && reason.status === 409
          ? "conflict"
          : "network"
      )
      setError(true)
    } finally {
      busy.current = false
      setSaving(false)
      setSubmittingAttempt(false)
    }
  }
  const persistRef = useRef(persist)
  useEffect(() => {
    persistRef.current = persist
  })
  useEffect(() => {
    if (!dirty || teacher || current.status !== "in_progress") return
    const timeout = window.setTimeout(() => void persistRef.current(), 1000)
    return () => window.clearTimeout(timeout)
  }, [answers, dirty, teacher, current.revision, current.status])
  useEffect(() => {
    const interval = window.setInterval(() => {
      const seconds = Math.max(
        0,
        Math.ceil(
          (Date.parse(current.expires_at) - (Date.now() + offset)) / 1000
        )
      )
      setRemaining(seconds)
      if (!seconds && !teacher && current.status === "in_progress")
        void persistRef.current(true)
    }, 1000)
    const online = () => void persistRef.current()
    window.addEventListener("online", online)
    const beforeUnload = (event: BeforeUnloadEvent) => {
      if (dirty) event.preventDefault()
    }
    window.addEventListener("beforeunload", beforeUnload)
    return () => {
      window.clearInterval(interval)
      window.removeEventListener("online", online)
      window.removeEventListener("beforeunload", beforeUnload)
    }
  }, [current.expires_at, current.status, dirty, offset, teacher])
  function change(id: string, answer: Attempt["answers"][string]) {
    serial.current += 1
    setAnswers((old) => ({ ...old, [id]: answer }))
    setDirty(true)
  }
  function selectQuestion(next: number) {
    setPosition(next)
    setVisited(previous => previous.includes(next) ? previous : [...previous, next])
  }
  function isAnswered(index: number) {
    const question = current.questions[index]
    if (!question) return false
    const answer = answers[question.id]
    if (question.kind === "matching") {
      const pairs = matchingAnswer(answer)
      return !!question.left?.length && question.left.every(left => !!pairs[left])
    }
    return Array.isArray(answer) ? answer.length > 0 : typeof answer === "string" && !!answer.trim()
  }
  const editable = !teacher && current.status === "in_progress" && remaining > 0
  const mediaAvailable = teacher || editable
  useEffect(() => {
    if (!mediaAvailable) return
    return () => cache.removeQueries({
      predicate: ({ queryKey }) => queryKey[0] === "attempt-visual-media"
        && queryKey[1] === token && typeof queryKey[2] === "string"
        && queryKey[2].startsWith(base + "/questions/"),
    })
  }, [base, cache, mediaAvailable, token])
  const grade = useMutation({
    mutationFn: ({ questionId, points, feedback }: { questionId: string; points: number; feedback: string }) =>
      send(`${base}/grades`, token, attemptSchema, {
        revision: current.revision, question_id: questionId, points, feedback,
      }, "PUT"),
    onSuccess: (next) => { setCurrent(next); setError(false) },
    onError: () => setError(true),
  })
  const release = useMutation({
    mutationFn: () => send(`${base}/release`, token, attemptSchema),
    onSuccess: (next) => { setCurrent(next); setError(false) },
    onError: () => setError(true),
  })
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-4">
        <h1 className="text-3xl font-bold tracking-tight">
          {t("attempt")} {current.number}
        </h1>
        <p role="timer" aria-live="off" className="rounded-lg border bg-folio-blue px-3 py-2 text-sm font-semibold text-folio-blue-ink tabular-nums">
          {t("remaining")}: {Math.floor(remaining / 60)}:
          {String(remaining % 60).padStart(2, "0")}
        </p>
      </div>
      <p role="status" className="text-sm text-muted-foreground">
        {t(current.status)} ·{" "}
        {t(saving ? "saving" : dirty ? "unsaved" : "saved")}
      </p>
      {error && (
        <div role="alert" className="flex flex-col gap-2">
          <p>{t("saveError")}</p>
          <Button variant="outline" onClick={() => void persist()}>
            {t("retry")}
          </Button>
        </div>
      )}
      {
        <NumberNav
          count={current.questions.length}
          sections={navigationSections(current.questions.map(questionSection))}
          current={position}
          select={selectQuestion}
          answered={teacher ? undefined : isAnswered}
        />
      }
      {current.questions.slice(position, position + 1).map((question) => {
        const mediaPath = `${base}/questions/${question.id}/media`
        const visuals = question.media?.filter(({ kind }) => kind !== "audio") ?? []
        const visualIds = visuals.map(({ id }) => id)
        return <section key="current-question" className={panel}>
          <h2 className="text-lg font-semibold leading-relaxed">
            {position + 1}. {question.prompt}
          </h2>
          <p className="text-sm text-muted-foreground">
            {question.points} {t("points")}
          </p>
          {mediaAvailable && visuals.map((media) => (
            <AttemptMedia
              key={`${question.id}/${media.id}`}
              media={media}
              token={token}
              path={mediaPath}
              visualIds={visualIds}
            />
          ))}
          {mediaAvailable && visited.map((index) => {
            const visitedQuestion = current.questions[index]
            return visitedQuestion?.media?.filter(({ kind }) => kind === "audio").map((media) => (
              <div key={`${visitedQuestion.id}/${media.id}`} hidden={index !== position}>
                <AttemptMedia media={media} token={token} active={index === position}
                  path={`${base}/questions/${visitedQuestion.id}/media/${media.id}`} />
              </div>
            ))
          })}
          <Fragment key={question.id}>
          {question.kind === "single" ? (
            <fieldset disabled={!editable} className="flex flex-col gap-3">
              <legend className="sr-only">{question.prompt}</legend>
              {question.options.map((option) => (
                <label
                  key={option.id}
                  className="flex min-h-11 items-center gap-3"
                >
                  <input
                    type="radio"
                    name={question.id}
                    checked={answers[question.id] === option.id}
                    onChange={() => change(question.id, option.id)}
                  />
                  {option.text}
                </label>
              ))}
            </fieldset>
          ) : question.kind === "multiple" ? (
            <fieldset disabled={!editable} className="flex flex-col gap-3">
              <legend className="sr-only">{question.prompt}</legend>
              {question.options.map((option) => (
                <label
                  key={option.id}
                  className="flex min-h-11 items-center gap-3"
                >
                  <input
                    type="checkbox"
                    checked={
                      Array.isArray(answers[question.id]) &&
                      (answers[question.id] as string[]).includes(option.id)
                    }
                    onChange={(event) => {
                      const previous = Array.isArray(answers[question.id])
                        ? (answers[question.id] as string[])
                        : []
                      change(
                        question.id,
                        event.target.checked
                          ? [...previous, option.id]
                          : previous.filter((id) => id !== option.id)
                      )
                    }}
                  />
                  {option.text}
                </label>
              ))}
            </fieldset>
          ) : question.kind === "matching" ? (
            <MatchingQuestion
              key={question.id}
              left={question.left ?? []}
              right={question.right ?? []}
              value={matchingAnswer(answers[question.id])}
              onChange={(pairs) => change(question.id, pairs)}
              disabled={!editable}
            />
          ) : (
            <label>
              {t("answer")}
              <textarea
                className={control}
                disabled={!editable}
                maxLength={10000}
                value={
                  typeof answers[question.id] === "string"
                    ? (answers[question.id] as string)
                    : ""
                }
                onChange={(event) => change(question.id, event.target.value)}
              />
            </label>
          )}
          {current.solutions?.[question.id] && (
            <section className="rounded-lg border border-success/40 bg-success/10 p-4">
              <h3 className="font-medium">{t("solutions")}</h3>
              <ul className="list-inside list-disc">
                {current.solutions[question.id].map((answer, index) => (
                  <li key={index}>{answer}</li>
                ))}
              </ul>
            </section>
          )}
          {current.grades?.[question.id] && (
            <p>
              {t("score")}:{" "}
              {current.grades[question.id]!.points ?? t("pendingReview")} ·{" "}
              {current.grades[question.id]!.feedback}
            </p>
          )}
          {teacher && !["in_progress", "released"].includes(current.status) && (
            <form
              className="flex flex-col gap-3"
              onSubmit={(event) => {
                event.preventDefault()
                if (grade.isPending || release.isPending) return
                const values = new FormData(event.currentTarget)
                grade.mutate({
                  questionId: question.id,
                  points: Number(values.get("points")),
                  feedback: String(values.get("feedback")),
                })
              }}
            >
              <label>
                {t("score")}
                <input
                  className={control}
                  type="number"
                  min="0"
                  max={question.points}
                  step="0.01"
                  name="points"
                  required
                />
              </label>
              <label>
                {t("feedback")}
                <textarea className={control} name="feedback" required />
              </label>
              <PendingButton type="submit" pending={grade.isPending && grade.variables?.questionId === question.id}
                disabled={grade.isPending || release.isPending} pendingAction="grading">{t("grade")}</PendingButton>
            </form>
          )}
          </Fragment>
        </section>
      })}
      {!teacher && current.questions.length > 1 && (
        <nav aria-label={t("questionNavigation")} className="flex flex-wrap items-center justify-between gap-3">
          <Button type="button" variant="outline" disabled={position === 0}
            onClick={() => selectQuestion(position - 1)}>{t("previousQuestion")}</Button>
          <span className="text-sm text-muted-foreground">
            {t("questionProgress", { current: position + 1, total: current.questions.length })}
          </span>
          <Button type="button" variant="outline" disabled={position === current.questions.length - 1}
            onClick={() => selectQuestion(position + 1)}>{t("nextQuestion")}</Button>
        </nav>
      )}
      {editable && (
        <PendingButton pending={submittingAttempt} pendingAction="sending"
          disabled={saving}
          onClick={() => {
            confirmation.ask(t("confirmSubmit"), () => void persist(true))
          }}
        >
          {t("submitAssessment")}
        </PendingButton>
      )}
      {teacher && current.status === "graded" && (
        <PendingButton pending={release.isPending} pendingAction="publishing" disabled={grade.isPending}
          onClick={() => {
            confirmation.ask(t("confirmRelease"), () => release.mutate())
          }}
        >
          {t("release")}
        </PendingButton>
      )}
      {confirmation.dialog}
    </>
  )
}

export function AttemptPage() {
  const { institutionId = "", groupId = "", attemptId = "" } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("classroom")
  const location = useLocation()
  const token = session?.user.id ?? ""
  const valid =
    [institutionId, groupId, attemptId].every(
      (id) => z.guid().safeParse(id).success
    ) && !!token
  const access = useQuery({
    queryKey: ["classroom-access", institutionId, groupId, session?.user.id],
    enabled: valid,
    queryFn: () =>
      api(
        `${pathFor(institutionId)}/classrooms/${groupId}/access`,
        token,
        accessSchema
      ),
  })
  const attempt = useQuery({
    queryKey: ["attempt", attemptId, session?.user.id],
    enabled: access.isSuccess,
    queryFn: () =>
      api(
        `${pathFor(institutionId)}/attempts/${attemptId}`,
        token,
        attemptSchema
      ),
    staleTime: 0,
    refetchOnWindowFocus: false,
  })
  if (!valid) return <p role="alert">{t("invalidRoute")}</p>
  if (isRouteAccessDenied(access.error, true) || isRouteAccessDenied(attempt.error, true))
    return <Navigate to="/" replace />
  if (access.isError || attempt.isError)
    return <p role="alert">{t("requestError")}</p>
  if (!access.data || !attempt.data) return <p role="status">{t("loading")}</p>
  const resultsActivityId = z.guid().safeParse(location.state?.resultsActivityId)
  return (
    <>
    {access.data.teacher && resultsActivityId.success ? (
      <Link className={buttonVariants({ variant: "outline", className: "w-fit" })}
        to={`${pathFor(institutionId)}/classrooms/${groupId}/activities/${resultsActivityId.data}/results`}>
        {t("backToResults")}
      </Link>
    ) : null}
    <AttemptForm
      key={attemptId}
      initial={attempt.data}
      institution={institutionId}
      group={groupId}
      token={token}
      teacher={access.data.teacher}
    />
    </>
  )
}
