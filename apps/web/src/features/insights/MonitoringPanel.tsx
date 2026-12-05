import { PendingButton } from "../../components/PendingButton"
import { useCallback, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { z } from "zod"
import { eventSchema, monitorSchema, read, reviewSchema, root, write, type Monitor } from "../../services/insights"
import { useMonitoringStream } from "./useMonitoringStream"

type Exam = { id: string; title: string }
const frame = "rounded-lg border border-border p-4"
const control = "min-h-11 rounded-md border border-input bg-background px-3 py-2 text-foreground"

export function MonitoringPanel({ institution, token, exams }: { institution: string; token: string; exams: Exam[] }) {
  const { t, i18n } = useTranslation("insights")
  const qc = useQueryClient()
  const [activity, setActivity] = useState("")
  const [attempt, setAttempt] = useState("")
  const [eventKind, setEventKind] = useState("")
  const [since, setSince] = useState("")
  const [until, setUntil] = useState("")
  const [classification, setClassification] = useState("technical")
  const [observation, setObservation] = useState("")
  const [eventId, setEventId] = useState("")
  const base = root(institution)
  const snapshotKey = ["monitor", institution, activity]
  const snapshot = useQuery({
    queryKey: snapshotKey, enabled: !!activity,
    queryFn: () => read(`${base}/monitoring/activities/${activity}`, token, monitorSchema),
    refetchInterval: 15000,
  })
  const onSnapshot = useCallback((value: Monitor) => qc.setQueryData(snapshotKey, value), [qc, institution, activity]) // eslint-disable-line react-hooks/exhaustive-deps
  const connection = useMonitoringStream(institution, activity, token, onSnapshot)
  const events = useQuery({
    queryKey: ["monitor-events", institution, attempt, eventKind, since, until], enabled: !!attempt,
    queryFn: () => { const params = new URLSearchParams(); if (eventKind) params.set("kind", eventKind); if (since) params.set("since", new Date(`${since}T00:00:00`).toISOString()); if (until) params.set("until", new Date(`${until}T23:59:59`).toISOString()); return read(`${base}/monitoring/attempts/${attempt}/events?${params}`, token, z.array(eventSchema)) },
  })
  const reviews = useQuery({
    queryKey: ["monitor-reviews", institution, attempt], enabled: !!attempt,
    queryFn: () => read(`${base}/monitoring/attempts/${attempt}/reviews`, token, z.array(reviewSchema)),
  })
  const addReview = useMutation({
    mutationFn: () => write(`${base}/monitoring/attempts/${attempt}/reviews`, token, reviewSchema, {
      classification, observation, event_id: eventId || null,
    }),
    onSuccess: () => { setObservation(""); setEventId(""); void qc.invalidateQueries({ queryKey: ["monitor-reviews", institution, attempt] }) },
  })
  const date = (value: string | null) => value ? new Intl.DateTimeFormat(i18n.language, { dateStyle: "short", timeStyle: "short" }).format(new Date(value)) : "—"
  const selected = snapshot.data?.attempts.find((item) => item.id === attempt)
  return <div className="flex flex-col gap-4">
    <section className={frame} aria-labelledby="monitor-heading">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div><h2 id="monitor-heading" className="text-xl font-semibold">{t("monitorTitle")}</h2><p className="text-sm text-muted-foreground">{t("monitorDescription")}</p></div>
        <span role="status" className="text-sm text-muted-foreground">{activity ? t(`connection_${connection}`) : t("selectExam")}</span>
      </div>
      <label className="mt-4 flex flex-col gap-1 text-sm">{t("exam")}
        <select className={control} value={activity} onChange={(event) => { setActivity(event.target.value); setAttempt("") }}>
          <option value="">{t("selectExam")}</option>
          {exams.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}
        </select>
      </label>
      {!exams.length && <p className="mt-3 text-sm text-muted-foreground">{t("emptyExams")}</p>}
      {snapshot.isPending && activity && <p role="status" className="mt-4">{t("loading")}</p>}
      {snapshot.isError && <p role="alert" className="mt-4 text-destructive">{t("requestError")}</p>}
      {snapshot.data && <>
        <p className="mt-4 text-sm text-muted-foreground">{t("serverUpdated", { time: date(snapshot.data.server_time) })}</p>
        {snapshot.data.attempts.length ? <ul className="mt-3 divide-y divide-border" aria-label={t("attempts")}>
          {snapshot.data.attempts.map((item) => <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
            <div className="min-w-0"><p className="font-medium">{item.display_name ?? item.student_id}</p><p className="text-sm text-muted-foreground">{t(`status_${item.status}`, item.status)} · {item.answered}/{item.total_questions} {t("answered")} · {t(`connectivity_${item.connectivity}`)}</p></div>
            <div className="flex items-center gap-3"><span className="text-sm tabular-nums">{Math.ceil(item.remaining_seconds / 60)} {t("minutesRemaining")}</span><Button variant="outline" onClick={() => { setAttempt(item.id); setEventId("") }}>{t("inspect")}</Button></div>
          </li>)}
        </ul> : <p className="mt-4 text-sm text-muted-foreground">{t("emptyAttempts")}</p>}
      </>}
    </section>
    {attempt && <section className={frame} aria-labelledby="incident-heading">
      <h2 id="incident-heading" className="text-lg font-semibold">{t("incidentHistory")}</h2>
      <p className="text-sm text-muted-foreground">{selected?.display_name ?? selected?.student_id}</p>
      <p className="mt-2 text-sm text-muted-foreground">{t("signalsNotice")}</p>
      <label className="mt-4 flex flex-col gap-1 text-sm sm:max-w-xs">{t("filterEvent")}
        <select className={control} value={eventKind} onChange={(event) => setEventKind(event.target.value)}>
          <option value="">{t("allEvents")}</option>
          {["started", "submitted", "expired", "released", "offline", "online", "hidden", "visible", "blur", "focus", "fullscreen_exit", "autosave_failed", "technical_error"].map((kind) => <option key={kind} value={kind}>{t(`event_${kind}`, kind)}</option>)}
        </select>
      </label>
      <div className="mt-3 flex flex-wrap gap-3">
        <label className="flex flex-col gap-1 text-sm">{t("since")}<input className={control} type="date" value={since} max={until || undefined} onChange={(event) => setSince(event.target.value)} /></label>
        <label className="flex flex-col gap-1 text-sm">{t("until")}<input className={control} type="date" value={until} min={since || undefined} onChange={(event) => setUntil(event.target.value)} /></label>
      </div>
      {events.isPending ? <p role="status">{t("loading")}</p> : events.isError ? <p role="alert">{t("requestError")}</p> : events.data?.length ? <ul className="mt-3 divide-y divide-border">
        {events.data.map((item) => <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm"><span>{t(`event_${item.kind}`, item.kind)} · {t(`source_${item.source}`)} · {date(item.observed_at)}</span>{item.source === "browser" && <Button variant="outline" onClick={() => setEventId(item.id)}>{t("reviewEvent")}</Button>}</li>)}
      </ul> : <p className="mt-3 text-sm text-muted-foreground">{t("emptyEvents")}</p>}
      <form className="mt-5 flex flex-col gap-3 border-t border-border pt-4" onSubmit={(event) => { event.preventDefault(); addReview.mutate() }}>
        <h3 className="font-medium">{t("humanReview")}</h3>
        {eventId && <p className="text-xs text-muted-foreground">{t("selectedEvent")}: {eventId}</p>}
        <label className="flex flex-col gap-1 text-sm">{t("classification")}
          <select className={control} value={classification} onChange={(event) => setClassification(event.target.value)}>
            {["technical", "explained", "inconclusive", "follow_up"].map((value) => <option key={value} value={value}>{t(`classification_${value}`)}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-sm">{t("observation")}
          <textarea className={control} value={observation} onChange={(event) => setObservation(event.target.value)} minLength={5} maxLength={2000} required />
        </label>
        <PendingButton pending={addReview.isPending} pendingAction="saving" type="submit">{t("saveReview")}</PendingButton>
        {addReview.isError && <p role="alert" className="text-destructive">{t("requestError")}</p>}
        {addReview.isSuccess && <p role="status">{t("reviewSaved")}</p>}
      </form>
      <h3 className="mt-5 font-medium">{t("reviewHistory")}</h3>
      {reviews.isPending ? <p role="status">{t("loading")}</p> : reviews.isError ? <p role="alert">{t("requestError")}</p> : reviews.data?.length ? <ul className="mt-2 divide-y divide-border">{reviews.data.map((item) => <li key={item.id} className="py-2 text-sm"><strong>{t(`classification_${item.classification}`)}</strong> · {date(item.created_at)}<p>{item.observation}</p></li>)}</ul> : <p className="text-sm text-muted-foreground">{t("emptyReviews")}</p>}
    </section>}
  </div>
}
