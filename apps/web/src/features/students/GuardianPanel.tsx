import { PendingButton } from "../../components/PendingButton"
import { StatusBadge } from "../../components/StatusBadge"
import { useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { api, ApiError } from "../../services/http"

const linkSchema = z.object({
  id: z.guid(), record_id: z.guid(), guardian_user_id: z.guid(),
  relationship_type: z.string(), can_view_attendance: z.boolean(), can_view_grades: z.boolean(),
  status: z.enum(["active", "revoked"]), verified_at: z.string(), revoked_at: z.string().nullable(),
})
type Link = z.infer<typeof linkSchema>
const control = "min-h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"

function ErrorNotice({ error }: { error: unknown }) {
  const { t } = useTranslation("students")
  if (!error) return null
  const key = error instanceof ApiError ? `error_${error.status}` : "requestError"
  return <p role="alert" className="text-sm text-destructive">{t(key, { defaultValue: t("requestError") })}</p>
}

function GuardianRow({ link, base, token, queryKey }: { link: Link; base: string; token: string; queryKey: readonly unknown[] }) {
  const { t } = useTranslation("students")
  const cache = useQueryClient()
  const [relationship, setRelationship] = useState(link.relationship_type)
  const [evidence, setEvidence] = useState("")
  const [attendance, setAttendance] = useState(link.can_view_attendance)
  const [grades, setGrades] = useState(link.can_view_grades)
  const update = useMutation({
    mutationFn: () => api(`${base}/guardian-links/${link.id}`, token, linkSchema, {
      method: "PUT", body: JSON.stringify({ relationship_type: relationship.trim(), evidence_ref: evidence.trim(), can_view_attendance: attendance, can_view_grades: grades }),
    }),
    onSuccess: () => { setEvidence(""); void cache.invalidateQueries({ queryKey }) },
  })
  const revoke = useMutation({
    mutationFn: () => api(`${base}/guardian-links/${link.id}/revoke`, token, linkSchema, { method: "POST" }),
    onSuccess: () => void cache.invalidateQueries({ queryKey }),
  })
  return <li className="rounded-md border border-border p-4">
    <div className="mb-3 flex flex-wrap justify-between gap-2"><strong className="break-all text-sm">{link.guardian_user_id}</strong><span className="text-sm"><StatusBadge status={link.status}>{t(`guardianStatus_${link.status}`)}</StatusBadge></span></div>
    <form className="grid gap-3 sm:grid-cols-2" onSubmit={(event: FormEvent) => { event.preventDefault(); if (relationship.trim().length >= 2 && evidence.trim().length >= 3) update.mutate() }}>
      <label className="text-sm">{t("relationship")}<input className={control} minLength={2} maxLength={80} required value={relationship} onChange={event => setRelationship(event.target.value)} /></label>
      <label className="text-sm">{t("evidenceRef")}<input className={control} minLength={3} maxLength={1000} required value={evidence} onChange={event => setEvidence(event.target.value)} /></label>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={attendance} onChange={event => setAttendance(event.target.checked)} />{t("viewAttendance")}</label>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={grades} onChange={event => setGrades(event.target.checked)} />{t("viewGrades")}</label>
      <div className="flex flex-wrap gap-2 sm:col-span-2"><PendingButton pending={update.isPending} pendingAction="saving" type="submit" disabled={update.isPending || relationship.trim().length < 2 || evidence.trim().length < 3}>{t("updateGuardian")}</PendingButton>{link.status === "active" && <PendingButton pending={revoke.isPending} type="button" variant="outline" onClick={() => revoke.mutate()}>{t("revokeGuardian")}</PendingButton>}</div>
    </form>
    <ErrorNotice error={update.error}/><ErrorNotice error={revoke.error}/>{update.isSuccess && <p role="status" className="text-sm">{t("guardianUpdated")}</p>}
  </li>
}

export function GuardianPanel({ institutionId, recordId, token, editable = false }: { institutionId: string; recordId: string; token: string; editable?: boolean }) {
  const { t } = useTranslation("students")
  const cache = useQueryClient()
  const [userId, setUserId] = useState("")
  const [relationship, setRelationship] = useState("")
  const [evidence, setEvidence] = useState("")
  const [attendance, setAttendance] = useState(false)
  const [grades, setGrades] = useState(false)
  const base = `/institutions/${institutionId}`
  const queryKey = ["guardians", institutionId, recordId]
  const links = useQuery({ queryKey, queryFn: () => api(`${base}/students/${recordId}/guardians`, token, z.array(linkSchema)) })
  const create = useMutation({
    mutationFn: () => api(`${base}/students/${recordId}/guardians`, token, linkSchema, {
      method: "POST", body: JSON.stringify({ guardian_user_id: userId, relationship_type: relationship.trim(), evidence_ref: evidence.trim(), can_view_attendance: attendance, can_view_grades: grades }),
    }),
    onSuccess: () => { setUserId(""); setRelationship(""); setEvidence(""); setAttendance(false); setGrades(false); void cache.invalidateQueries({ queryKey }) },
  })
  const invalidUser = !!userId && !z.guid().safeParse(userId).success
  return <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="guardians-heading">
    <h2 id="guardians-heading" className="mb-2 text-lg font-medium">{t("guardians")}</h2>
    {editable && <><p className="mb-4 text-sm text-muted-foreground">{t("guardianHint")}</p>
    <form className="mb-5 grid gap-3 sm:grid-cols-2" onSubmit={(event: FormEvent) => { event.preventDefault(); if (!invalidUser && userId && relationship.trim().length >= 2 && evidence.trim().length >= 3) create.mutate() }}>
      <label className="text-sm">{t("guardianUserId")}<input className={control} value={userId} onChange={event => setUserId(event.target.value)} aria-invalid={invalidUser} required /></label>
      <label className="text-sm">{t("relationship")}<input className={control} minLength={2} maxLength={80} value={relationship} onChange={event => setRelationship(event.target.value)} required /></label>
      <label className="text-sm sm:col-span-2">{t("evidenceRef")}<input className={control} minLength={3} maxLength={1000} value={evidence} onChange={event => setEvidence(event.target.value)} required /></label>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={attendance} onChange={event => setAttendance(event.target.checked)} />{t("viewAttendance")}</label>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={grades} onChange={event => setGrades(event.target.checked)} />{t("viewGrades")}</label>
      {invalidUser && <p role="alert" className="text-sm text-destructive sm:col-span-2">{t("invalidAccountId")}</p>}
      <PendingButton pending={create.isPending} type="submit" className="w-fit" disabled={create.isPending || invalidUser}>{t("linkGuardian")}</PendingButton>
    </form>
    <ErrorNotice error={create.error}/>{create.isSuccess && <p role="status" className="text-sm">{t("guardianLinked")}</p>}</>}
    {links.isPending ? <p role="status">{t("loading")}</p> : links.isError ? <ErrorNotice error={links.error}/> : links.data?.length ? <ul className="space-y-3">
      {links.data.map(link => editable
        ? <GuardianRow key={link.id} link={link} base={base} token={token} queryKey={queryKey}/>
        : <li key={link.id} className="flex flex-wrap items-center gap-2 rounded-md border p-3">
          {link.relationship_type} <StatusBadge status={link.status}>{t(`guardianStatus_${link.status}`)}</StatusBadge>
        </li>)}
    </ul> : <p role="status" className="text-sm">{t("emptyGuardians")}</p>}
  </section>
}
