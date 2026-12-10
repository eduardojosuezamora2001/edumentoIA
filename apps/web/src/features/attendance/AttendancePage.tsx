import { PendingButton } from "../../components/PendingButton"
import { StatusBadge } from "../../components/StatusBadge"
import { Badge } from "@workspace/ui/components/badge"
import { useId, useState, type FormEvent } from "react"
import { Link, useParams } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { FilterHeading, FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { PageHeading, useActionConfirmation } from "../../components/WorkspaceUI"
import { z } from "zod"
import { useAuth } from "../auth/provider"
import { api, ApiError } from "../../services/http"

const uuid = z.guid()
const classSessionSchema = z.object({ id: uuid, group_id: uuid, occurs_on: z.string(), label: z.string(), created_at: z.string() })
const rosterSchema = z.object({ enrollment_id: uuid, record_id: uuid, display_name: z.string() })
const entrySchema = z.object({ id: uuid, session_id: uuid, enrollment_id: uuid, status: z.enum(["present", "absent", "late"]), observation: z.string(), recorded_at: z.string() })
const summarySchema = z.object({ group_id: uuid, sessions: z.number(), present: z.number(), absent: z.number(), late: z.number(), justified: z.number() })
const justificationSchema = z.object({ id: uuid, entry_id: uuid, reason: z.string(), status: z.enum(["submitted", "accepted", "rejected"]), submitted_at: z.string(), decided_at: z.string().nullable(), decision_reason: z.string().nullable() })
const revisionSchema = z.object({ id: uuid, old_status: z.string(), new_status: z.string(), old_observation: z.string(), new_observation: z.string(), reason: z.string(), changed_by: uuid, changed_at: z.string() })
type Entry = z.infer<typeof entrySchema>
type RosterEntry = z.infer<typeof rosterSchema>
const control = "min-h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"

function ErrorNotice({ error }: { error: unknown }) {
  const { t } = useTranslation("attendance")
  if (!error) return null
  const key = error instanceof ApiError ? `error_${error.status}` : "requestError"
  return <p role="alert" className="text-sm text-destructive">{t(key, { defaultValue: t("requestError") })}</p>
}

function JustificationPanel({ base, token, entry, canDecide }: { base: string; token: string; entry: Entry; canDecide: boolean }) {
  const { t } = useTranslation("attendance")
  const cache = useQueryClient()
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState("")
  const [decisionReason, setDecisionReason] = useState("")
  const queryKey = ["attendance-justification", base, entry.id]
  const justification = useQuery({
    queryKey, enabled: open,
    queryFn: () => api(`${base}/attendance/${entry.id}/justification`, token, justificationSchema),
  })
  const submit = useMutation({
    mutationFn: () => api(`${base}/attendance/${entry.id}/justification`, token, justificationSchema, { method: "POST", body: JSON.stringify({ reason: reason.trim() }) }),
    onSuccess: () => { setReason(""); void cache.invalidateQueries({ queryKey }) },
  })
  const decide = useMutation({
    mutationFn: (status: "accepted" | "rejected") => api(`${base}/attendance/${entry.id}/justification/decision`, token, justificationSchema, { method: "POST", body: JSON.stringify({ status, reason: decisionReason.trim() }) }),
    onSuccess: () => { setDecisionReason(""); void cache.invalidateQueries({ queryKey }); void cache.invalidateQueries({ queryKey: ["attendance-summary", base] }) },
  })
  if (entry.status === "present") return null
  const missing = justification.error instanceof ApiError && justification.error.status === 404
  return <details className="mt-3 border-t border-border pt-3" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer text-sm font-medium">{t("justification")}</summary>
    {open && (justification.isPending ? <p role="status">{t("loading")}</p> : justification.isError && !missing ? <ErrorNotice error={justification.error}/> : justification.data ? <div className="mt-3 space-y-3 text-sm">
      <p><StatusBadge status={justification.data.status}>{t(`justification_${justification.data.status}`)}</StatusBadge> · {justification.data.reason}</p>
      {justification.data.decision_reason && <p>{t("decisionReason")}: {justification.data.decision_reason}</p>}
      {justification.data.status === "submitted" && canDecide && <form className="flex flex-wrap items-end gap-2" onSubmit={event => event.preventDefault()}>
        <label className="min-w-0 flex-1">{t("decisionReason")}<input className={control} required minLength={3} maxLength={500} value={decisionReason} onChange={event => setDecisionReason(event.target.value)} /></label>
        <PendingButton pending={decide.isPending && decide.variables === "accepted"} variant="success" type="button" disabled={decide.isPending || decisionReason.trim().length < 3} onClick={() => decide.mutate("accepted")}>{t("accept")}</PendingButton>
        <PendingButton pending={decide.isPending && decide.variables === "rejected"} variant="destructive" type="button" disabled={decide.isPending || decisionReason.trim().length < 3} onClick={() => decide.mutate("rejected")}>{t("reject")}</PendingButton>
      </form>}
      <ErrorNotice error={decide.error}/>
    </div> : <form className="mt-3 flex flex-wrap items-end gap-2" onSubmit={(event: FormEvent) => { event.preventDefault(); if (reason.trim().length >= 3) submit.mutate() }}>
      <label className="min-w-0 flex-1 text-sm">{t("justificationReason")}<input className={control} required minLength={3} maxLength={1000} value={reason} onChange={event => setReason(event.target.value)} /></label>
      <PendingButton pending={submit.isPending} pendingAction="sending" type="submit">{t("submitJustification")}</PendingButton>
      <ErrorNotice error={submit.error}/>
    </form>)}
  </details>
}

const statuses = ["present", "late", "absent"] as const
const attendanceTone = { present: "success", late: "warning", absent: "destructive" } as const

type Draft = { status: Entry["status"] | ""; observation: string; correctionReason: string }

function attendanceChange(draft: Draft | undefined, entry: Entry | undefined) {
  if (!draft?.status) return null
  const observation = draft.status === "present" ? (entry?.status === "present" ? entry.observation : "") : draft.observation.trim()
  if (entry?.status === draft.status && entry.observation === observation) return null
  return { status: draft.status, observation, reason: draft.correctionReason.trim() }
}

function AttendanceRow({ base, token, student, entry, canDecide, draft, onDraft, disabled }: {
  base: string
  token: string
  student: RosterEntry
  entry?: Entry
  canDecide: boolean
  draft?: Draft
  onDraft: (draft: Draft) => void
  disabled: boolean
}) {
  const { t } = useTranslation("attendance")
  const id = useId()
  const [historyOpen, setHistoryOpen] = useState(false)
  const values = draft ?? { status: entry?.status ?? "", observation: entry?.observation ?? "", correctionReason: "" }
  const { status, observation, correctionReason } = values
  const change = attendanceChange(draft, entry)
  const needsObservation = status === "late" || status === "absent"
  const revisions = useQuery({
    queryKey: ["attendance-revisions", base, entry?.id], enabled: !!entry && historyOpen,
    queryFn: () => api(base + "/attendance/" + entry!.id + "/revisions", token, z.array(revisionSchema)),
  })
  return <tr data-dirty={change ? "" : undefined}
    className="transition-colors focus-within:bg-muted/50 data-dirty:bg-warning/10">
    <th scope="row" className="px-3 py-3 align-top text-left font-medium">
      <div className="flex items-center gap-2">
        <span aria-hidden="true" className="grid size-8 shrink-0 place-items-center rounded-full bg-muted text-xs text-muted-foreground">
          {student.display_name.trim().split(/\s+/).slice(0, 2).map(word => Array.from(word)[0]).join("").toLocaleUpperCase()}
        </span>
        <span className="min-w-0 break-words">{student.display_name}</span>
      </div>
      {entry && <div className="mt-2 max-w-64 font-normal">
        <JustificationPanel base={base} token={token} entry={entry} canDecide={canDecide} />
        <details className="mt-2 text-xs" onToggle={event => setHistoryOpen(event.currentTarget.open)}>
          <summary className="cursor-pointer">{t("history")}</summary>
          {historyOpen && (revisions.isPending ? <p role="status">{t("loading")}</p> : revisions.isError ? <ErrorNotice error={revisions.error} /> :
            revisions.data?.length ? <ul className="mt-2 grid gap-1">{revisions.data.map(row => <li key={row.id}>{t(row.old_status)} → {t(row.new_status)} · {row.reason}</li>)}</ul> : <p>{t("noCorrections")}</p>)}
        </details>
      </div>}
    </th>
    <td className="px-3 py-3 align-top">
      <div role="group" aria-label={t("status") + " · " + student.display_name} className="flex flex-wrap gap-1">
        {statuses.map(value => <Button key={value} type="button" size="sm" variant={status === value ? attendanceTone[value] : "outline"}
          aria-pressed={status === value} disabled={disabled}
          onClick={() => onDraft({ ...values, status: value })}>{t(value)}</Button>)}
      </div>
    </td>
    <td className="px-3 py-3 align-top">
      <Input aria-label={t(status === "late" ? "lateReason" : status === "absent" ? "absenceReason" : "observation")}
        placeholder={t("noObservation")} value={needsObservation ? observation : ""}
        maxLength={500} disabled={disabled || !needsObservation}
        onChange={event => onDraft({ ...values, observation: event.target.value })} />
      {entry && change && <Field className="mt-2">
        <FieldLabel htmlFor={id}>{t("correctionReason")}</FieldLabel>
        <Input id={id} minLength={3} maxLength={500} value={correctionReason} disabled={disabled}
          onChange={event => onDraft({ ...values, correctionReason: event.target.value })} />
      </Field>}
    </td>
    <td className="px-3 py-3 align-top">
      <Badge variant={entry ? attendanceTone[entry.status] : "outline"}>
        {entry ? t(entry.status) : t("unrecorded")}
      </Badge>
    </td>
  </tr>
}

function AttendanceRoster({ base, token, sessionId, students, entries, loading, canDecide, sessionLabel }: {
  base: string
  token: string
  sessionId: string
  sessionLabel?: string
  students: RosterEntry[]
  entries: Entry[]
  loading: boolean
  canDecide: boolean
}) {
  const { t, i18n } = useTranslation("attendance")
  const confirmation = useActionConfirmation()
  const cache = useQueryClient()
  const id = useId()
  const [search, setSearch] = useState("")
  const [statusFilter, setStatusFilter] = useState("")
  const [limit, setLimit] = useState(10)
  const [requestedPage, setPage] = useState(1)
  const [drafts, setDrafts] = useState<Record<string, Draft | undefined>>({})
  const entryByStudent = new Map(entries.map(entry => [entry.enrollment_id, entry]))
  const entriesKey = ["attendance-entries", base, sessionId, token]
  const changes = students.flatMap(student => {
    const enrollmentId = student.enrollment_id
    const entry = entryByStudent.get(enrollmentId)
    const change = attendanceChange(drafts[enrollmentId], entry)
    return change ? [{ enrollmentId, entry, change }] : []
  })
  const save = useMutation({
    mutationFn: async (pending: typeof changes) => {
      const failures: unknown[] = []
      for (const { enrollmentId, entry, change } of pending) {
        try {
          const { status, observation, reason } = change
          const saved = await api(entry ? base + "/attendance/" + entry.id : base + "/sessions/" + sessionId + "/attendance",
            token, entrySchema, {
              method: entry ? "PATCH" : "POST",
              body: JSON.stringify(entry ? { status, observation, reason } : { enrollment_id: enrollmentId, status, observation }),
            })
          cache.setQueryData<Entry[]>(entriesKey, previous => [
            ...(previous ?? []).filter(row => row.enrollment_id !== saved.enrollment_id), saved,
          ])
          setDrafts(previous => ({ ...previous, [enrollmentId]: undefined }))
          void cache.invalidateQueries({ queryKey: ["attendance-revisions", base, saved.id] })
        } catch (error) {
          failures.push(error)
        }
      }
      if (failures.length) throw failures[0]
    },
    onSettled: async () => {
      await Promise.all([
        cache.invalidateQueries({ queryKey: entriesKey }),
        cache.invalidateQueries({ queryKey: ["attendance-summary", base] }),
      ])
    },
  })
  const unmarked = students.filter(student => !entryByStudent.has(student.enrollment_id) && !drafts[student.enrollment_id]?.status)
  const recorded = students.flatMap(student => {
    const entry = entryByStudent.get(student.enrollment_id)
    return entry ? [entry] : []
  })
  const present = recorded.filter(entry => entry.status === "present").length
  const metrics = [
    { label: t("groupTotal"), value: students.length },
    { label: t("present"), value: present },
    { label: t("absentOrLate"), value: recorded.length - present },
    { label: t("unrecorded"), value: students.length - recorded.length },
  ]
  const disabled = !sessionId || loading || save.isPending
  const correcting = changes.some(item => !!item.entry)
  const normalize = (value: string) => value.normalize("NFD").replace(/\p{M}/gu, "").toLocaleLowerCase(i18n.language)
  const normalizedSearch = normalize(search.trim())
  const filtered = students.filter(student =>
    normalize(student.display_name).includes(normalizedSearch)
    && (!statusFilter || (entryByStudent.get(student.enrollment_id)?.status ?? "unrecorded") === statusFilter)
  )
  const lastPage = Math.max(1, Math.ceil(filtered.length / limit))
  const page = Math.min(requestedPage, lastPage)

  return <><FilterLayout>
    <FilterHeading title={t("roster")} description={sessionLabel} headingAs="h2">
      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="outline" disabled={disabled || !unmarked.length}
          onClick={() => setDrafts(previous => ({
            ...previous, ...Object.fromEntries(unmarked.map(student => [
              student.enrollment_id, { status: "present", observation: "", correctionReason: "" } satisfies Draft,
            ])),
          }))}>{t("markPresent")}</Button>
      </div>
    </FilterHeading>
    <div className="flex flex-col gap-3">
      {!sessionId && <p className="text-sm text-muted-foreground">{t("sessionRequired")}</p>}
      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border bg-border sm:grid-cols-4">
        {metrics.map(item => <div key={item.label} className="bg-card p-3 sm:p-4">
          <dt className="text-sm text-muted-foreground">{item.label}</dt>
          <dd className="text-xl font-semibold tabular-nums">{loading ? "—" : item.value}</dd>
        </div>)}
      </dl>
      <ErrorNotice error={save.error} />
      {save.isSuccess && <p role="status" className="text-sm">{t("saved")}</p>}
      <FieldGroup className="grid gap-3 rounded-lg border bg-card p-4 sm:grid-cols-2">
        <Field>
          <FieldLabel htmlFor={`${id}-search`}>{t("findStudent")}</FieldLabel>
          <Input id={`${id}-search`} type="search" value={search} onChange={event => { setSearch(event.target.value); setPage(1) }} />
        </Field>
        <Field>
          <FieldLabel htmlFor={`${id}-filter`}>{t("savedStatus")}</FieldLabel>
          <NativeSelect id={`${id}-filter`} className="w-full" value={statusFilter} onChange={event => { setStatusFilter(event.target.value); setPage(1) }}>
            <NativeSelectOption value="">{t("allStatuses")}</NativeSelectOption>
            <NativeSelectOption value="unrecorded">{t("unrecorded")}</NativeSelectOption>
            {statuses.map(value => <NativeSelectOption key={value} value={value}>{t(value)}</NativeSelectOption>)}
          </NativeSelect>
        </Field>
      </FieldGroup>
    </div>
    <FilterPanel>
      <FilterResults filterKey={JSON.stringify([search, statusFilter])} limit={limit} page={page} loading={loading}>
        {loading ? <p className="p-4" role="status">{t("loading")}</p> : filtered.length ? (
          <table aria-label={t("roster")} className="w-full min-w-[48rem] text-left text-sm">
            <thead className="sticky top-0 border-b bg-muted">
              <tr>
                <th scope="col" className="px-3 py-2">{t("studentColumn")}</th>
                <th scope="col" className="px-3 py-2">{t("status")}</th>
                <th scope="col" className="min-w-44 px-3 py-2">{t("observationColumn")}</th>
                <th scope="col" className="px-3 py-2">{t("recordColumn")}</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {filtered.slice((page - 1) * limit, page * limit).map(student => <AttendanceRow
                key={student.enrollment_id} base={base} token={token} student={student}
                entry={entryByStudent.get(student.enrollment_id)} draft={drafts[student.enrollment_id]}
                onDraft={value => setDrafts(previous => ({ ...previous, [student.enrollment_id]: value }))}
                canDecide={canDecide} disabled={disabled}
              />)}
            </tbody>
          </table>
        ) : <p className="p-4" role="status">{t(students.length ? "noMatchingStudents" : "emptyRoster")}</p>}
      </FilterResults>
      <FilterPagination
        limit={limit}
        pageSizes={[10, 20, 50]}
        page={page}
        loading={loading}
        onLimitChange={value => { setLimit(value); setPage(1) }}
        hasPrevious={page > 1}
        hasNext={page < lastPage}
        previous={() => setPage(page - 1)}
        next={() => setPage(page + 1)}
      >
        <PendingButton pending={save.isPending} pendingAction="saving" type="button" size="sm" variant="success"
          disabled={disabled || !changes.length || changes.some(item => !!item.entry && item.change.reason.length < 3)}
          onClick={() => confirmation.ask(t(correcting ? "confirmCorrections" : "confirmAttendance", { count: changes.length }),
            () => save.mutate(changes), "success")}>
          {t(correcting ? "correct" : "record")}
        </PendingButton>
      </FilterPagination>
    </FilterPanel>
  </FilterLayout>{confirmation.dialog}</>
}

export function AttendancePage() {
  const { institutionId = "", groupId = "" } = useParams()
  return <AttendanceGroup key={JSON.stringify([institutionId, groupId])} institutionId={institutionId} groupId={groupId} />
}

function AttendanceGroup({ institutionId, groupId }: { institutionId: string; groupId: string }) {
  const { session } = useAuth()
  const { t } = useTranslation("attendance")
  const cache = useQueryClient()
  const labelId = useId()
  const [label, setLabel] = useState("")
  const [selection, setSelected] = useState<string | null>(null)
  const token = session?.user.id ?? ""
  const valid = uuid.safeParse(institutionId).success && uuid.safeParse(groupId).success && !!token
  const base = `/institutions/${institutionId}`
  const sessions = useQuery({ queryKey: ["attendance-sessions", base, groupId, session?.user.id], enabled: valid, queryFn: () => api(`${base}/groups/${groupId}/sessions`, token, z.array(classSessionSchema)) })
  const selected = selection ?? sessions.data?.[0]?.id ?? ""
  const currentSession = sessions.data?.find(item => item.id === selected)
  const roster = useQuery({ queryKey: ["attendance-roster", base, groupId, selected, session?.user.id], enabled: valid && sessions.isSuccess, queryFn: ({ signal }) => api(`${base}/groups/${groupId}/roster${selected ? `?session_id=${selected}` : ""}`, token, z.array(rosterSchema), { signal }) })
  const entries = useQuery({ queryKey: ["attendance-entries", base, selected, session?.user.id], enabled: valid && !!selected, queryFn: () => api(`${base}/sessions/${selected}/attendance`, token, z.array(entrySchema)) })
  const summary = useQuery({ queryKey: ["attendance-summary", base, groupId, session?.user.id], enabled: valid, queryFn: () => api(`${base}/groups/${groupId}/attendance/summary`, token, summarySchema) })
  const capability = useQuery({ queryKey: ["academic-access", institutionId, session?.user.id], enabled: valid, queryFn: () => api(`${base}/academic/capabilities`, token, z.object({ manage: z.boolean(), my_groups: z.boolean() })) })
  const create = useMutation({
    mutationFn: () => api(`${base}/groups/${groupId}/sessions`, token, classSessionSchema, { method: "POST", body: JSON.stringify({ label: label.trim() }) }),
    onSuccess: row => {
      setLabel("")
      setSelected(row.id)
      void cache.invalidateQueries({ queryKey: ["attendance-sessions", base, groupId] })
      void cache.invalidateQueries({ queryKey: ["attendance-summary", base] })
      void cache.invalidateQueries({ queryKey: ["student-course-sessions", `${base}/classrooms/${groupId}/sessions`] })
    },
  })
  if (!valid) return <p role="alert">{t("invalidScope")}</p>
  return <div className="flex flex-col gap-6">
    <PageHeading title={t("title")} description={t("scopeHint")}
      action={<Link className="text-sm font-medium text-primary underline underline-offset-4" to={`${base}/classrooms/${groupId}`}>{t("back")}</Link>} />
    <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="session-heading"><h2 id="session-heading" className="mb-3 text-lg font-medium">{t("sessions")}</h2>
      <p className="mb-3 text-sm text-muted-foreground">{t("sessionAutomaticDate")}</p>
      <form className="mb-4" onSubmit={(event: FormEvent) => { event.preventDefault(); if (!create.isPending) create.mutate() }}>
        <FieldGroup className="gap-3 sm:grid sm:grid-cols-[1fr_auto] sm:items-end">
          <Field>
            <FieldLabel htmlFor={labelId}>{t("sessionLabelOptional")}</FieldLabel>
            <Input id={labelId} value={label} onChange={event => setLabel(event.target.value)} maxLength={100} disabled={create.isPending} />
          </Field>
          <PendingButton pending={create.isPending} pendingAction="saving" type="submit">{t("createSession")}</PendingButton>
        </FieldGroup>
      </form><ErrorNotice error={create.error}/>
      {sessions.isPending ? <p role="status">{t("loading")}</p> : sessions.isError ? <ErrorNotice error={sessions.error}/> : sessions.data?.length ? <label className="block max-w-md text-sm">{t("selectSession")}<select className={control} value={selected} onChange={event => setSelected(event.target.value)}><option value="">{t("selectSession")}</option>{sessions.data.map(item => <option key={item.id} value={item.id}>{[item.occurs_on, item.label].filter(Boolean).join(" · ")}</option>)}</select></label> : <p role="status" className="text-sm">{t("emptySessions")}</p>}
    </section>
    <ErrorNotice error={roster.error ?? entries.error}/>
    {!roster.isError && !entries.isError && !sessions.isError && <AttendanceRoster
      key={`${base}:${groupId}:${selected}`}
      base={base}
      token={token}
      sessionId={selected}
      sessionLabel={currentSession ? [currentSession.label, currentSession.occurs_on].filter(Boolean).join(" · ") : undefined}
      students={roster.data ?? []}
      entries={entries.data ?? []}
      loading={roster.isPending || (!!selected && entries.isPending)}
      canDecide={capability.data?.manage ?? false}
    />}
    {summary.data && <details className="rounded-lg border bg-card p-4">
      <summary className="cursor-pointer text-sm font-medium">{t("summary")}</summary>
      <dl className="mt-3 grid grid-cols-2 gap-3 text-sm sm:grid-cols-5">
        {(["sessions", "present", "absent", "late", "justified"] as const).map(key => <div key={key}>
          <dt className="text-muted-foreground">{t(key)}</dt>
          <dd className="text-lg font-semibold tabular-nums">{summary.data[key]}</dd>
        </div>)}
      </dl>
    </details>}
  </div>
}
