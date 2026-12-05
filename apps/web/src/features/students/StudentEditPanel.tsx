import { PendingButton } from "../../components/PendingButton"
import { useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { api, ApiError } from "../../services/http"

const studentSchema = z.object({ id: z.guid(), display_name: z.string(), status: z.string(), linked_user_id: z.guid().nullable() })
const revisionSchema = z.object({ id: z.guid(), old_payload: z.record(z.string(), z.unknown()), new_payload: z.record(z.string(), z.unknown()), reason: z.string(), changed_by: z.guid(), changed_at: z.string() })
const control = "min-h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
type Student = z.infer<typeof studentSchema>

function StudentEditForm({ institutionId, token, student }: { institutionId: string; token: string; student: Student }) {
  const { t } = useTranslation("students")
  const cache = useQueryClient()
  const base = `/institutions/${institutionId}`
  const [name, setName] = useState(student.display_name)
  const [linkedUser, setLinkedUser] = useState(student.linked_user_id ?? "")
  const [status, setStatus] = useState<"active" | "inactive">(student.status === "inactive" ? "inactive" : "active")
  const [reason, setReason] = useState("")
  const invalidLinkedUser = !!linkedUser && !z.guid().safeParse(linkedUser).success
  const update = useMutation({
    mutationFn: () => api(`${base}/students/${student.id}`, token, studentSchema, { method: "PATCH", body: JSON.stringify({ display_name: name.trim(), linked_user_id: linkedUser || null, status, reason: reason.trim() }) }),
    onSuccess: () => {
      setReason("")
      void cache.invalidateQueries({ queryKey: ["student-record", institutionId, student.id] })
      void cache.invalidateQueries({ queryKey: ["students", institutionId] })
      void cache.invalidateQueries({ queryKey: ["student-revisions", institutionId, student.id] })
      void cache.invalidateQueries({ queryKey: ["student-enrollments", institutionId, student.id] })
    },
  })
  if (student.status === "transferred") return <p role="status" className="text-sm text-muted-foreground">{t("transferredReadOnly")}</p>
  return <>
    <form className="grid gap-3 sm:grid-cols-2" onSubmit={(event: FormEvent) => { event.preventDefault(); if (name.trim().length >= 2 && !invalidLinkedUser && reason.trim().length >= 3) update.mutate() }}>
      <label className="text-sm">{t("displayName")}<input className={control} minLength={2} maxLength={200} required value={name} onChange={event => setName(event.target.value)} /></label>
      <label className="text-sm">{t("linkedUser")}<input className={control} value={linkedUser} onChange={event => setLinkedUser(event.target.value)} aria-invalid={invalidLinkedUser} /></label>
      <label className="text-sm">{t("studentStatus")}<select className={control} value={status} onChange={event => setStatus(event.target.value as "active" | "inactive")}><option value="active">{t("status_active")}</option><option value="inactive">{t("status_inactive")}</option></select></label>
      <label className="text-sm">{t("changeReason")}<input className={control} minLength={3} maxLength={500} required value={reason} onChange={event => setReason(event.target.value)} /></label>
      <p className="text-sm text-muted-foreground sm:col-span-2">{t("studentEditHint")}</p>
      {invalidLinkedUser && <p role="alert" className="text-sm text-destructive sm:col-span-2">{t("invalidAccountId")}</p>}
      <PendingButton pending={update.isPending} pendingAction="saving" type="submit" className="w-fit" disabled={update.isPending || invalidLinkedUser || reason.trim().length < 3}>{t("saveChanges")}</PendingButton>
    </form>
    {update.isError && <p role="alert" className="text-sm text-destructive">{update.error instanceof ApiError && update.error.status === 409 ? t("error_409") : t("requestError")}</p>}
    {update.isSuccess && <p role="status" className="text-sm">{t("studentUpdated")}</p>}
  </>
}

export function StudentEditPanel({ institutionId, recordId, token }: { institutionId: string; recordId: string; token: string }) {
  const { t } = useTranslation("students")
  const base = `/institutions/${institutionId}`
  const record = useQuery({ queryKey: ["student-record", institutionId, recordId], queryFn: () => api(`${base}/students/${recordId}`, token, studentSchema) })
  const revisions = useQuery({ queryKey: ["student-revisions", institutionId, recordId], queryFn: () => api(`${base}/students/${recordId}/revisions`, token, z.array(revisionSchema)) })
  return <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="student-edit-heading">
    <h2 id="student-edit-heading" className="mb-3 text-lg font-medium">{t("editStudent")}</h2>
    {record.isPending ? <p role="status">{t("loading")}</p> : record.isError ? <p role="alert" className="text-sm text-destructive">{t("requestError")}</p> : <StudentEditForm key={`${record.data.id}:${record.data.display_name}:${record.data.status}:${record.data.linked_user_id}`} institutionId={institutionId} token={token} student={record.data} />}
    <details className="mt-4 border-t border-border pt-3"><summary className="cursor-pointer text-sm">{t("changeHistory")}</summary>{revisions.isPending ? <p role="status">{t("loading")}</p> : revisions.isError ? <p role="alert">{t("requestError")}</p> : revisions.data?.length ? <ol className="mt-2 space-y-2 text-sm">{revisions.data.map(row => <li key={row.id}>{row.changed_at.slice(0, 10)} · {row.reason}</li>)}</ol> : <p className="text-sm">{t("noChanges")}</p>}</details>
  </section>
}
