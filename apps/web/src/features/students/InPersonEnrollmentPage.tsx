import { useState } from "react"
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link, useParams, useSearchParams } from "react-router-dom"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { PendingButton } from "../../components/PendingButton"
import { PageHeading } from "../../components/WorkspaceUI"
import { classroomManagementOptions } from "../../services/classroom"
import { resendEnrollment, submitEnrollment, type EnrollmentRequest } from "../../services/enrollment"
import { ApiError } from "../../services/http"
import { allOptions } from "../academic/classroom-setup-options"
import { useAuth } from "../auth/provider"

export function InPersonEnrollmentPage() {
  const { institutionId = "" } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("students")
  const user = session?.user.id ?? ""
  const valid = !!user && z.guid().safeParse(institutionId).success
  const permission = useQuery({ ...classroomManagementOptions(institutionId, user), enabled: valid })
  return <>
    <PageHeading title={t("inPersonEnrollment")} />
    {valid && permission.isPending ? <p role="status">{t("common:loading")}</p>
      : permission.isError ? <p role="alert">{t("common:requestError")}</p>
      : valid && permission.data?.manage ? <EnrollmentForm key={institutionId + user} institution={institutionId} user={user} />
      : <p role="alert">{t("common:forbidden")}</p>}
  </>
}

function EnrollmentForm({ institution, user }: { institution: string; user: string }) {
  const { t } = useTranslation("students")
  const client = useQueryClient()
  const [params, setParams] = useSearchParams()
  const batch = z.guid().safeParse(params.get("enrollment"))
  const [requestId, setRequestId] = useState(() => crypto.randomUUID())
  const [adult, setAdult] = useState(false)
  const [students, setStudents] = useState(() => [crypto.randomUUID()])
  const [sections, periods] = useQueries({
    queries: ["sections", "periods"].map(resource => ({
      queryKey: ["classroom-setup", institution, user, resource],
      queryFn: () => allOptions(institution, resource, user),
    })),
  })
  const activePeriods = new Map(periods.data?.filter(row => row.status === "active").map(row => [row.id, row.name]))
  const options = sections.data?.filter(row => row.status === "active" && row.period_id && activePeriods.has(row.period_id)) ?? []
  const mutation = useMutation({
    mutationFn: (data: EnrollmentRequest | string) => typeof data === "string"
      ? resendEnrollment(institution, user, data)
      : submitEnrollment(institution, user, data),
    onSuccess: result => {
      setParams({ enrollment: result.batch_id }, { replace: true })
      void client.invalidateQueries()
    },
  })
  const status = mutation.data?.email_status
  const error = mutation.error instanceof ApiError ? mutation.error : undefined
  const busy = mutation.isPending
  const activeStudents = adult ? students.slice(0, 1) : students
  const errorKey = error?.status === 409 ? (error.detail === "Section placement unavailable" ? "admissionSectionError" : "admissionDuplicate")
    : error?.status === 422 ? "admissionValidation"
    : error?.status === 429 ? "admissionResendWait" : "common:requestError"
  return <section className="mx-auto max-w-4xl space-y-5">
    {mutation.isError && <p role="alert" className="text-destructive">{t(errorKey)}</p>}
    {batch.success ? <div className="space-y-4 rounded-xl border bg-card p-5">
      <h2 className="font-semibold">{t("admissionRegistered")}</h2>
      <p role="status">{t(status === "sent" ? "admissionSent" : status === "failed" ? "admissionSendFailed" : status === "unconfigured" ? "admissionEmailUnavailable" : status === "complete" ? "admissionActivated" : "admissionResendHint")}</p>
      <Link className="inline-block underline" to={`/institutions/${institution}/students/search`}>{t("studentSearch")}</Link>
      <div className="flex flex-wrap gap-3">
        {status !== "complete" && <PendingButton pending={busy} pendingAction="sending" onClick={() => mutation.mutate(batch.data)}>{t("admissionResend")}</PendingButton>}
        <Button variant="outline" disabled={busy} onClick={() => {
          mutation.reset()
          setRequestId(crypto.randomUUID())
          setStudents([crypto.randomUUID()])
          setParams({}, { replace: true })
        }}>{t("admissionNew")}</Button>
      </div>
    </div> : <form className="grid gap-5" onSubmit={event => {
      event.preventDefault()
      const fields = new FormData(event.currentTarget)
      const field = (name: string) => String(fields.get(name) ?? "").trim()
      mutation.mutate({
        batch_id: requestId,
        guardian: adult ? undefined : { name: field("guardianName"), identity_number: field("guardianIdentity"), email: field("email") },
        adult_email: adult ? field("email") : undefined,
        students: activeStudents.map(id => ({
          name: field(id + "name"),
          identity_number: field(id + "identity"),
          birth_date: field(id + "birth"),
          section_id: field(id + "section") || null,
          relationship: adult ? undefined : field(id + "relationship"),
        })),
        verified: fields.has("verified"),
      })
    }}>
      <fieldset disabled={busy} className="grid gap-4 rounded-xl border bg-card p-5">
        <legend className="px-1 font-semibold">{t("admissionMode")}</legend>
        <label className="flex items-center gap-2"><input type="checkbox" checked={adult} onChange={event => setAdult(event.target.checked)} />{t("admissionAdult")}</label>
        <div className="grid gap-3 sm:grid-cols-2">
          {!adult && <>
            <Field name="guardianName" label={t("admissionGuardianName")} minLength={2} maxLength={160} />
            <Field name="guardianIdentity" label={t("admissionGuardianIdentity")} minLength={4} maxLength={40} />
          </>}
          <Field key={String(adult)} name="email" type="email" label={t(adult ? "admissionAdultEmail" : "admissionGuardianEmail")} maxLength={254} />
        </div>
      </fieldset>
      {(sections.isPending || periods.isPending) && <p role="status">{t("common:loading")}</p>}
      {(sections.isError || periods.isError) && <p role="alert">{t("common:requestError")}</p>}
      {sections.isSuccess && periods.isSuccess && !options.length && <p role="status">{t("admissionNoSections")}</p>}
      {activeStudents.map((id, index) => <fieldset key={id} disabled={busy} className="grid gap-4 rounded-xl border bg-card p-5">
        <legend className="px-1 font-semibold">{t("admissionStudent", { number: index + 1 })}</legend>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field name={id + "name"} label={t("admissionStudentName")} minLength={2} maxLength={160} />
          <Field name={id + "identity"} label={t("admissionStudentIdentity")} minLength={4} maxLength={40} />
          <Field name={id + "birth"} type="date" label={t("admissionBirthDate")} />
          <label className="grid gap-1 text-sm">{t("admissionSection")}
            <select className="h-10 rounded-md border bg-background px-3" name={id + "section"} defaultValue="">
              <option value="">{t("admissionSectionPending")}</option>
              {options.map(section => <option key={section.id} value={section.id}>
                {[section.code, section.name, activePeriods.get(section.period_id ?? "")].filter(Boolean).join(" · ")}
              </option>)}
            </select>
          </label>
          {!adult && <>
            <Field name={id + "relationship"} label={t("admissionRelationship")} minLength={2} maxLength={80} />
            <label className="grid gap-1 text-sm">{t("admissionEvidence")}<Input disabled /></label>
          </>}
        </div>
        {!adult && students.length > 1 && <Button className="justify-self-start" type="button" variant="outline" onClick={() => setStudents(current => current.filter(item => item !== id))}>{t("admissionRemoveStudent")}</Button>}
      </fieldset>)}
      {!adult && students.length < 10 && <Button className="justify-self-start" type="button" variant="outline" disabled={busy} onClick={() => setStudents(current => [...current, crypto.randomUUID()])}>{t("admissionAddStudent")}</Button>}
      <label className="flex items-start gap-2"><input className="mt-1" type="checkbox" name="verified" required disabled={busy} />{t(adult ? "admissionVerifyAdult" : "admissionVerifyFamily")}</label>
      <PendingButton className="justify-self-start" type="submit" pending={busy} pendingAction="saving">{t("admissionSubmit")}</PendingButton>
    </form>}
  </section>
}

function Field({ label, ...props }: { label: string; name: string; type?: string; minLength?: number; maxLength?: number }) {
  return <label className="grid gap-1 text-sm">{label}<Input required {...props} /></label>
}
