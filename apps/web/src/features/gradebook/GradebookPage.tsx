import { PendingButton } from "../../components/PendingButton"
import { StatusBadge } from "../../components/StatusBadge"
import { PageHeading } from "../../components/WorkspaceUI"
import { useState, type FormEvent } from "react"
import { Link, useParams } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { z } from "zod"
import { useAuth } from "../auth/provider"
import { api, ApiError } from "../../services/http"
import { classroomActivityOptions } from "../../services/classroom"

const uuid = z.guid()
const decimal = z.union([z.string(), z.number()])
const schemeSchema = z.object({ id: uuid, offering_id: uuid, name: z.string(), status: z.enum(["draft", "active"]) })
const categorySchema = z.object({ id: uuid, scheme_id: uuid, name: z.string(), weight: decimal })
const configSchema = z.object({ scheme: schemeSchema.nullable(), categories: z.array(categorySchema) })
const groupSchema = z.object({ id: uuid, offering_id: uuid, status: z.string() })
const offeringSchema = z.object({ id: uuid, period_id: uuid })
const rosterSchema = z.object({ enrollment_id: uuid, record_id: uuid, display_name: z.string() })
const itemSchema = z.object({ id: uuid, group_id: uuid, activity_id: uuid, category_id: uuid, max_points: decimal })
const gradeSchema = z.object({ id: uuid, item_id: uuid, enrollment_id: uuid, points: decimal, status: z.enum(["draft", "published"]), source: z.enum(["manual", "assessment"]), source_attempt_id: uuid.nullable(), comment: z.string() })
const resultSchema = z.object({ enrollment_id: uuid, result_percent: decimal.nullable(), complete: z.boolean(), closed: z.boolean() })
const closureSchema = z.object({ id: uuid, group_id: uuid, closed_by: uuid, closed_at: z.string() })
const totalsSchema = z.object({ present: z.number(), absent: z.number(), late: z.number(), justified: z.number() })
const groupReportSchema = z.object({ group_id: uuid, period_id: uuid, active_enrollments: z.number(), attendance: totalsSchema, grade_items: z.number(), published_grades: z.number(), complete_enrollments: z.number(), closed: z.boolean() })
const periodReportSchema = z.object({ period_id: uuid, status: z.string(), groups: z.array(groupReportSchema) })
const rectificationSchema = z.object({ id: uuid, entry_id: uuid, proposed_points: decimal, reason: z.string(), status: z.enum(["requested", "approved", "rejected", "executed"]), requested_by: uuid, reviewed_by: uuid.nullable(), executed_by: uuid.nullable() })
const revisionSchema = z.object({ id: uuid, old_points: decimal, new_points: decimal, old_status: z.string(), new_status: z.string(), reason: z.string(), changed_by: uuid, changed_at: z.string() })
type Grade = z.infer<typeof gradeSchema>
type Item = z.infer<typeof itemSchema>
type RosterEntry = z.infer<typeof rosterSchema>
const control = "min-h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"

function ErrorNotice({ error }: { error: unknown }) {
  const { t } = useTranslation("gradebook")
  if (!error) return null
  const key = error instanceof ApiError ? `error_${error.status}` : "requestError"
  return <p role="alert" className="text-sm text-destructive">{t(key, { defaultValue: t("requestError") })}</p>
}

function RectificationPanel({ base, token, grade, canManage }: { base: string; token: string; grade: Grade; canManage: boolean }) {
  const { t } = useTranslation("gradebook")
  const cache = useQueryClient()
  const [open, setOpen] = useState(false)
  const [proposed, setProposed] = useState("")
  const [reason, setReason] = useState("")
  const key = ["grade-rectifications", base, grade.id]
  const requests = useQuery({ queryKey: key, enabled: open, queryFn: () => api(`${base}/grades/${grade.id}/rectifications`, token, z.array(rectificationSchema)) })
  const create = useMutation({
    mutationFn: () => api(`${base}/grades/${grade.id}/rectifications`, token, rectificationSchema, { method: "POST", body: JSON.stringify({ proposed_points: proposed, reason: reason.trim() }) }),
    onSuccess: () => { setProposed(""); setReason(""); void cache.invalidateQueries({ queryKey: key }) },
  })
  const decide = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "approve" | "reject" | "execute" }) => api(`${base}/grade-rectifications/${id}/${action}`, token, rectificationSchema, { method: "POST" }),
    onSuccess: () => { void cache.invalidateQueries({ queryKey: key }); void cache.invalidateQueries({ queryKey: ["grade-entries", base] }) },
  })
  const revisions = useQuery({ queryKey: ["grade-revisions", base, grade.id], enabled: open, queryFn: () => api(`${base}/grades/${grade.id}/revisions`, token, z.array(revisionSchema)) })
  return <details className="mt-3 border-t border-border pt-3" onToggle={event => setOpen(event.currentTarget.open)}><summary className="cursor-pointer text-sm font-medium">{t("rectificationsAndHistory")}</summary>
    {open && <div className="mt-3 space-y-4 text-sm">
      <form className="grid gap-2 sm:grid-cols-[1fr_2fr_auto] sm:items-end" onSubmit={(event: FormEvent) => { event.preventDefault(); if (reason.trim().length >= 3) create.mutate() }}>
        <label>{t("proposedPoints")}<input className={control} type="number" min="0" step="0.01" required value={proposed} onChange={event => setProposed(event.target.value)} /></label>
        <label>{t("reason")}<input className={control} minLength={3} maxLength={500} required value={reason} onChange={event => setReason(event.target.value)} /></label>
        <PendingButton pending={create.isPending} pendingAction="sending" type="submit">{t("requestRectification")}</PendingButton>
      </form><ErrorNotice error={create.error}/>
      {requests.isPending ? <p role="status">{t("loading")}</p> : requests.isError ? <ErrorNotice error={requests.error}/> : requests.data?.length ? <ul className="space-y-2">{requests.data.map(request => <li key={request.id} className="rounded-md border border-border p-3"><p><StatusBadge status={request.status}>{t(`rectification_${request.status}`)}</StatusBadge> · {String(request.proposed_points)} · {request.reason}</p>{canManage && request.status === "requested" && <div className="mt-2 flex gap-2"><PendingButton pending={decide.isPending} variant="success" type="button" onClick={() => decide.mutate({ id: request.id, action: "approve" })}>{t("approve")}</PendingButton><PendingButton pending={decide.isPending} variant="destructive" type="button" onClick={() => decide.mutate({ id: request.id, action: "reject" })}>{t("reject")}</PendingButton></div>}{canManage && request.status === "approved" && <PendingButton pending={decide.isPending} className="mt-2" type="button" onClick={() => decide.mutate({ id: request.id, action: "execute" })}>{t("execute")}</PendingButton>}</li>)}</ul> : <p>{t("noRectifications")}</p>}
      <ErrorNotice error={decide.error}/>
      <h4 className="font-medium">{t("history")}</h4>{revisions.isPending ? <p role="status">{t("loading")}</p> : revisions.isError ? <ErrorNotice error={revisions.error}/> : revisions.data?.length ? <ul className="space-y-1">{revisions.data.map(revision => <li key={revision.id}>{String(revision.old_points)} → {String(revision.new_points)} · {revision.reason}</li>)}</ul> : <p>{t("noHistory")}</p>}
    </div>}
  </details>
}

function GradeRow({ base, token, student, item, grade, canManage }: { base: string; token: string; student: RosterEntry; item: Item; grade?: Grade; canManage: boolean }) {
  const { t } = useTranslation("gradebook")
  const cache = useQueryClient()
  const [points, setPoints] = useState(grade ? String(grade.points) : "")
  const [attemptId, setAttemptId] = useState("")
  const [comment, setComment] = useState(grade?.comment ?? "")
  const [reason, setReason] = useState("")
  const invalidAttempt = !!attemptId && !uuid.safeParse(attemptId).success
  const save = useMutation({
    mutationFn: () => api(`${base}/grade-items/${item.id}/grades`, token, gradeSchema, { method: "POST", body: JSON.stringify({ enrollment_id: student.enrollment_id, points: attemptId ? null : points, attempt_id: attemptId || null, comment: comment.trim(), reason: grade ? reason.trim() : null }) }),
    onSuccess: () => { setReason(""); void cache.invalidateQueries({ queryKey: ["grade-entries", base] }); void cache.invalidateQueries({ queryKey: ["grade-result", base] }); void cache.invalidateQueries({ queryKey: ["group-report", base] }) },
  })
  const publish = useMutation({ mutationFn: () => api(`${base}/grades/${grade!.id}/publish`, token, gradeSchema, { method: "POST" }), onSuccess: () => { void cache.invalidateQueries({ queryKey: ["grade-entries", base] }); void cache.invalidateQueries({ queryKey: ["group-report", base] }) } })
  return <li className="rounded-lg border border-border bg-card p-4"><div className="mb-3 flex flex-wrap justify-between gap-2"><strong>{student.display_name}</strong><span className="text-sm text-muted-foreground">{grade ? `${String(grade.points)} / ${String(item.max_points)} · ${t(grade.status)}` : t("ungraded")}</span></div>
    <form className="grid gap-3 sm:grid-cols-2" onSubmit={(event: FormEvent) => { event.preventDefault(); if (!invalidAttempt && (attemptId || points) && (!grade || reason.trim().length >= 3)) save.mutate() }}>
      <label className="text-sm">{t("points")}<input className={control} type="number" min="0" max={String(item.max_points)} step="0.01" value={points} disabled={!!attemptId} required={!attemptId} onChange={event => setPoints(event.target.value)} /></label>
      <label className="text-sm">{t("attemptId")}<input className={control} value={attemptId} onChange={event => setAttemptId(event.target.value)} aria-invalid={invalidAttempt} /></label>
      <label className="text-sm">{t("comment")}<input className={control} value={comment} maxLength={1000} onChange={event => setComment(event.target.value)} /></label>
      {grade && <label className="text-sm">{t("reason")}<input className={control} minLength={3} maxLength={500} required value={reason} onChange={event => setReason(event.target.value)} /></label>}
      <PendingButton pending={save.isPending} pendingAction="grading" type="submit" className="w-fit" disabled={save.isPending || invalidAttempt || (!!grade && reason.trim().length < 3)}>{grade ? t("correctGrade") : t("recordGrade")}</PendingButton>
      {grade?.status === "draft" && <PendingButton pending={publish.isPending} pendingAction="publishing" type="button" variant="outline" className="w-fit" onClick={() => publish.mutate()}>{t("publish")}</PendingButton>}
    </form>
    {invalidAttempt && <p role="alert" className="text-sm text-destructive">{t("invalidAttempt")}</p>}<ErrorNotice error={save.error}/><ErrorNotice error={publish.error}/>{save.isSuccess && <p role="status" className="text-sm">{t("saved")}</p>}
    {grade && <RectificationPanel base={base} token={token} grade={grade} canManage={canManage}/>}
  </li>
}

export function GradebookPage() {
  const { institutionId = "", groupId = "" } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("gradebook")
  const cache = useQueryClient()
  const [schemeName, setSchemeName] = useState("")
  const [categoryName, setCategoryName] = useState("")
  const [weight, setWeight] = useState("")
  const [activityId, setActivityId] = useState("")
  const [categoryId, setCategoryId] = useState("")
  const [selectedItem, setSelectedItem] = useState("")
  const [selectedEnrollment, setSelectedEnrollment] = useState("")
  const token = session?.user.id ?? ""
  const base = `/institutions/${institutionId}`
  const valid = uuid.safeParse(institutionId).success && uuid.safeParse(groupId).success && !!token
  const capability = useQuery({ queryKey: ["gradebook-access", institutionId, session?.user.id], enabled: valid, queryFn: () => api(`${base}/academic/capabilities`, token, z.object({ manage: z.boolean(), close_year: z.boolean() })) })
  const canManage = capability.data?.manage ?? false
  const group = useQuery({ queryKey: ["gradebook-group", base, groupId], enabled: valid && canManage, queryFn: () => api(`${base}/academic/groups/${groupId}`, token, groupSchema) })
  const offering = useQuery({ queryKey: ["gradebook-offering", base, group.data?.offering_id], enabled: !!group.data && canManage, queryFn: () => api(`${base}/academic/offerings/${group.data!.offering_id}`, token, offeringSchema) })
  const config = useQuery({ queryKey: ["gradebook-config", base, groupId], enabled: valid, queryFn: () => api(`${base}/groups/${groupId}/gradebook-config`, token, configSchema) })
  const roster = useQuery({ queryKey: ["gradebook-roster", base, groupId], enabled: valid, queryFn: () => api(`${base}/groups/${groupId}/roster`, token, z.array(rosterSchema)) })
  const items = useQuery({ queryKey: ["grade-items", base, groupId], enabled: valid, queryFn: () => api(`${base}/groups/${groupId}/grade-items`, token, z.array(itemSchema)) })
  const activities = useQuery({
    ...classroomActivityOptions(institutionId, groupId, token),
    enabled: valid && (config.data?.scheme?.status === "active" || !!items.data?.length),
  })
  const selected = items.data?.find(item => item.id === selectedItem)
  const grades = useQuery({
    queryKey: ["grade-entries", base, groupId, selected?.id, token],
    enabled: valid && !!selected,
    queryFn: ({ signal }) => api(`${base}/groups/${groupId}/grades?item_id=${selected!.id}`, token, z.array(gradeSchema), { signal }),
  })
  const result = useQuery({ queryKey: ["grade-result", base, groupId, selectedEnrollment], enabled: !!selectedEnrollment, queryFn: () => api(`${base}/groups/${groupId}/enrollments/${selectedEnrollment}/grade-result`, token, resultSchema) })
  const groupReport = useQuery({ queryKey: ["group-report", base, groupId], enabled: valid, queryFn: () => api(`${base}/groups/${groupId}/academic-report`, token, groupReportSchema) })
  const periodReport = useQuery({ queryKey: ["period-report", base, offering.data?.period_id], enabled: valid && canManage && !!offering.data, queryFn: () => api(`${base}/periods/${offering.data!.period_id}/academic-report`, token, periodReportSchema) })
  const createScheme = useMutation({ mutationFn: () => api(`${base}/grade-schemes`, token, schemeSchema, { method: "POST", body: JSON.stringify({ offering_id: group.data!.offering_id, name: schemeName.trim() }) }), onSuccess: () => { setSchemeName(""); void cache.invalidateQueries({ queryKey: ["gradebook-config", base, groupId] }) } })
  const addCategory = useMutation({ mutationFn: () => api(`${base}/grade-schemes/${config.data!.scheme!.id}/categories`, token, categorySchema, { method: "POST", body: JSON.stringify({ name: categoryName.trim(), weight }) }), onSuccess: () => { setCategoryName(""); setWeight(""); void cache.invalidateQueries({ queryKey: ["gradebook-config", base, groupId] }) } })
  const activate = useMutation({ mutationFn: () => api(`${base}/grade-schemes/${config.data!.scheme!.id}/activate`, token, schemeSchema, { method: "POST" }), onSuccess: () => void cache.invalidateQueries({ queryKey: ["gradebook-config", base, groupId] }) })
  const createItem = useMutation({ mutationFn: () => api(`${base}/groups/${groupId}/grade-items`, token, itemSchema, { method: "POST", body: JSON.stringify({ activity_id: activityId, category_id: categoryId }) }), onSuccess: () => { setActivityId(""); setCategoryId(""); void cache.invalidateQueries({ queryKey: ["grade-items", base, groupId] }) } })
  const closeGroup = useMutation({ mutationFn: () => api(`${base}/groups/${groupId}/close-gradebook`, token, closureSchema, { method: "POST" }), onSuccess: () => { void cache.invalidateQueries({ queryKey: ["gradebook-group", base, groupId] }); void cache.invalidateQueries({ queryKey: ["grade-result", base] }) } })
  const closePeriod = useMutation({ mutationFn: () => api(`${base}/periods/${offering.data!.period_id}/close`, token, z.object({ period_id: uuid, status: z.literal("closed") }), { method: "POST" }) })
  if (!valid) return <p role="alert">{t("invalidScope")}</p>
  return <div className="flex flex-col gap-6">
    <PageHeading title={t("title")} description={t("scopeHint")}
      action={<Link className="text-sm font-medium text-primary underline underline-offset-4"
        to={periodReport.data?.status === "closed" ? `${base}/academic/periods` : `${base}/classrooms/${groupId}`}>
        {periodReport.data?.status === "closed" ? t("academic:periods") : t("back")}
      </Link>} />
    <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="scheme-heading"><h2 id="scheme-heading" className="mb-3 text-lg font-medium">{t("scheme")}</h2>
      {config.isPending ? <p role="status">{t("loading")}</p> : config.isError ? <ErrorNotice error={config.error}/> : config.data?.scheme ? <div className="space-y-4"><p className="text-sm">{config.data.scheme.name} · {t(config.data.scheme.status)}</p><ul className="space-y-1 text-sm">{config.data.categories.map(category => <li key={category.id}>{category.name} · {String(category.weight)}%</li>)}</ul>
        {canManage && config.data.scheme.status === "draft" && <><form className="grid gap-3 sm:grid-cols-[2fr_1fr_auto] sm:items-end" onSubmit={(event: FormEvent) => { event.preventDefault(); addCategory.mutate() }}><label className="text-sm">{t("categoryName")}<input className={control} minLength={2} maxLength={120} required value={categoryName} onChange={event => setCategoryName(event.target.value)} /></label><label className="text-sm">{t("weight")}<input className={control} type="number" min="0.01" max="100" step="0.01" required value={weight} onChange={event => setWeight(event.target.value)} /></label><PendingButton pending={addCategory.isPending} pendingAction="saving" type="submit">{t("addCategory")}</PendingButton></form><ErrorNotice error={addCategory.error}/><PendingButton pending={activate.isPending} type="button" variant="outline" disabled={activate.isPending || config.data.categories.reduce((sum, row) => sum + Number(row.weight), 0) !== 100} onClick={() => activate.mutate()}>{t("activate")}</PendingButton><ErrorNotice error={activate.error}/></>}
      </div> : canManage && group.data ? <form className="flex flex-wrap items-end gap-3" onSubmit={(event: FormEvent) => { event.preventDefault(); if (schemeName.trim().length >= 2) createScheme.mutate() }}><label className="min-w-0 flex-1 text-sm">{t("schemeName")}<input className={control} minLength={2} maxLength={160} required value={schemeName} onChange={event => setSchemeName(event.target.value)} /></label><PendingButton pending={createScheme.isPending} pendingAction="saving" type="submit">{t("createScheme")}</PendingButton><ErrorNotice error={createScheme.error}/></form> : <p role="status" className="text-sm">{t("schemeMissing")}</p>}
    </section>
    <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="item-heading"><h2 id="item-heading" className="mb-3 text-lg font-medium">{t("items")}</h2>
      {config.data?.scheme?.status === "active" && <form className="mb-4 grid gap-3 sm:grid-cols-[2fr_1fr_auto] sm:items-end" onSubmit={(event: FormEvent) => { event.preventDefault(); if (activityId && categoryId) createItem.mutate() }}><label className="text-sm">{t("activity")}<select className={control} required value={activityId} onChange={event => setActivityId(event.target.value)}><option value="">{t("selectActivity")}</option>{activities.data?.filter(activity => activity.status !== "draft" && !items.data?.some(item => item.activity_id === activity.id)).map(activity => <option key={activity.id} value={activity.id}>{activity.title}</option>)}</select></label><label className="text-sm">{t("category")}<select className={control} required value={categoryId} onChange={event => setCategoryId(event.target.value)}><option value="">{t("selectCategory")}</option>{config.data.categories.map(category => <option key={category.id} value={category.id}>{category.name}</option>)}</select></label><PendingButton pending={createItem.isPending} pendingAction="saving" type="submit">{t("addItem")}</PendingButton></form>}
      <ErrorNotice error={createItem.error}/>{activities.isError && <ErrorNotice error={activities.error}/>}
      {items.isPending ? <p role="status">{t("loading")}</p> : items.isError ? <ErrorNotice error={items.error}/> : items.data?.length ? <ul className="divide-y divide-border">{items.data.map(item => <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-2"><span>{activities.data?.find(activity => activity.id === item.activity_id)?.title ?? item.activity_id} · {String(item.max_points)} {t("pointsShort")}</span><Button type="button" variant="outline" onClick={() => setSelectedItem(item.id)}>{t("openItem")}</Button></li>)}</ul> : <p role="status">{t("emptyItems")}</p>}
    </section>
    {selected && <section aria-labelledby="grades-heading"><h2 id="grades-heading" className="mb-3 text-lg font-medium">{t("grades")}</h2>{roster.isPending || grades.isPending ? <p role="status">{t("loading")}</p> : roster.isError ? <ErrorNotice error={roster.error}/> : grades.isError ? <ErrorNotice error={grades.error}/> : roster.data?.length ? <ul className="space-y-3">{roster.data.map(student => <GradeRow key={`${selected.id}:${student.enrollment_id}:${grades.data?.find(grade => grade.item_id === selected.id && grade.enrollment_id === student.enrollment_id)?.id ?? "new"}`} base={base} token={token} student={student} item={selected} grade={grades.data?.find(grade => grade.item_id === selected.id && grade.enrollment_id === student.enrollment_id)} canManage={canManage}/>)}</ul> : <p role="status">{t("emptyRoster")}</p>}</section>}
    <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="result-heading"><h2 id="result-heading" className="mb-3 text-lg font-medium">{t("result")}</h2><label className="block max-w-md text-sm">{t("student")}<select className={control} value={selectedEnrollment} onChange={event => setSelectedEnrollment(event.target.value)}><option value="">{t("selectStudent")}</option>{roster.data?.map(student => <option key={student.enrollment_id} value={student.enrollment_id}>{student.display_name}</option>)}</select></label>{selectedEnrollment && (result.isPending ? <p role="status">{t("loading")}</p> : result.isError ? <ErrorNotice error={result.error}/> : <p className="mt-3 text-sm">{result.data?.complete ? `${String(result.data.result_percent)}%` : t("incompleteResult")}{result.data?.closed ? ` · ${t("closed")}` : ""}</p>)}</section>
    <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="report-heading"><h2 id="report-heading" className="mb-3 text-lg font-medium">{t("report")}</h2>{groupReport.isPending ? <p role="status">{t("loading")}</p> : groupReport.isError ? <ErrorNotice error={groupReport.error}/> : groupReport.data && <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4"><div><dt>{t("activeEnrollments")}</dt><dd className="font-semibold">{groupReport.data.active_enrollments}</dd></div><div><dt>{t("publishedGradeCount")}</dt><dd className="font-semibold">{groupReport.data.published_grades}</dd></div><div><dt>{t("completeEnrollments")}</dt><dd className="font-semibold">{groupReport.data.complete_enrollments}</dd></div><div><dt>{t("attendanceCount")}</dt><dd className="font-semibold">{groupReport.data.attendance.present + groupReport.data.attendance.absent + groupReport.data.attendance.late}</dd></div></dl>}{canManage && periodReport.data && <p className="mt-3 text-sm text-muted-foreground">{t("periodGroups", { count: periodReport.data.groups.length })} · {t("periodStatus")}: {periodReport.data.status}</p>}</section>
    {canManage && <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="closure-heading"><h2 id="closure-heading" className="mb-3 text-lg font-medium">{t("closure")}</h2><p className="mb-3 text-sm text-muted-foreground">{t("closureHint")}</p><div className="flex flex-wrap gap-3"><PendingButton pending={closeGroup.isPending} type="button" disabled={closeGroup.isPending || group.data?.status === "closed"} onClick={() => closeGroup.mutate()}>{t("closeGroup")}</PendingButton>{capability.data?.close_year && <PendingButton pending={closePeriod.isPending} type="button" variant="outline" disabled={closePeriod.isPending || !offering.data} onClick={() => closePeriod.mutate()}>{t("closePeriod")}</PendingButton>}</div><ErrorNotice error={closeGroup.error}/><ErrorNotice error={closePeriod.error}/>{closeGroup.isSuccess && <p role="status" className="text-sm">{t("groupClosed")}</p>}{closePeriod.isSuccess && <p role="status" className="text-sm">{t("periodClosed")}</p>}</section>}
  </div>
}
