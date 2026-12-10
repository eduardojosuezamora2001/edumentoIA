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
import { birthDateLimits, enrollmentApiErrors, validateEnrollmentFields } from "./enrollment-validation"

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
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const activeStudents = adult ? students.slice(0, 1) : students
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
    onError: (error, request) => {
      if (typeof request !== "string" && error instanceof ApiError) {
        setFieldErrors(enrollmentApiErrors(error, activeStudents))
      }
    },
  })
  const status = mutation.data?.email_status
  const error = mutation.error instanceof ApiError ? mutation.error : undefined
  const busy = mutation.isPending
  const dateLimits = birthDateLimits(adult)
  const fieldError = (name: string) => fieldErrors[name] ? t(fieldErrors[name]) : undefined
  const showRequestError = mutation.isError && (
    batch.success ? typeof mutation.variables === "string"
      : !error || !Object.keys(enrollmentApiErrors(error, activeStudents)).length
  )
  const errorKey = error?.status === 409 ? (error.detail === "Section placement unavailable" ? "admissionSectionError" : "admissionDuplicate")
    : error?.status === 422 ? "admissionValidation"
    : error?.status === 429 ? "admissionResendWait" : "common:requestError"
  return <section className="mx-auto max-w-4xl space-y-5">
    {showRequestError && <p role="alert" className="text-destructive">{t(errorKey)}</p>}
    {batch.success ? <div className="space-y-4 rounded-xl border bg-card p-5">
      <h2 className="font-semibold">{t("admissionRegistered")}</h2>
      <p role="status">{t(status === "sent" ? "admissionSent" : status === "failed" ? "admissionSendFailed" : status === "unconfigured" ? "admissionEmailUnavailable" : status === "complete" ? "admissionActivated" : "admissionResendHint")}</p>
      <Link className="inline-block underline" to={`/institutions/${institution}/students/search`}>{t("studentSearch")}</Link>
      <div className="flex flex-wrap gap-3">
        {status !== "complete" && <PendingButton pending={busy} pendingAction="sending" onClick={() => mutation.mutate(batch.data)}>{t("admissionResend")}</PendingButton>}
        <Button variant="outline" disabled={busy} onClick={() => {
          mutation.reset()
          setFieldErrors({})
          setRequestId(crypto.randomUUID())
          setStudents([crypto.randomUUID()])
          setParams({}, { replace: true })
        }}>{t("admissionNew")}</Button>
      </div>
    </div> : <form className="grid gap-5" noValidate onChange={event => {
      const target = event.target
      if (!(target instanceof HTMLInputElement || target instanceof HTMLSelectElement) || !fieldErrors[target.name]) return
      setFieldErrors(current => {
        const next = { ...current }
        delete next[target.name]
        return next
      })
    }} onSubmit={event => {
      event.preventDefault()
      if (busy) return
      mutation.reset()
      const errors = validateEnrollmentFields(event.currentTarget, adult)
      setFieldErrors(errors)
      const first = Object.keys(errors)[0]
      if (first) {
        const field = event.currentTarget.elements.namedItem(first)
        if (field instanceof HTMLElement) field.focus()
        return
      }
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
        <label className="flex items-center gap-2"><input type="checkbox" checked={adult} onChange={event => {
          setAdult(event.target.checked)
          setFieldErrors({})
          mutation.reset()
        }} />{t("admissionAdult")}</label>
        <div className="grid gap-3 sm:grid-cols-2">
          {!adult && <>
            <Field name="guardianName" error={fieldError("guardianName")} label={t("admissionGuardianName")} minLength={2} maxLength={160} />
            <Field name="guardianIdentity" error={fieldError("guardianIdentity")} label={t("admissionGuardianIdentity")} minLength={4} maxLength={40} />
          </>}
          <Field key={String(adult)} name="email" error={fieldError("email")} type="email" label={t(adult ? "admissionAdultEmail" : "admissionGuardianEmail")} maxLength={254} />
        </div>
      </fieldset>
      {(sections.isPending || periods.isPending) && <p role="status">{t("common:loading")}</p>}
      {(sections.isError || periods.isError) && <p role="alert">{t("common:requestError")}</p>}
      {sections.isSuccess && periods.isSuccess && !options.length && <p role="status">{t("admissionNoSections")}</p>}
      {activeStudents.map((id, index) => <fieldset key={id} disabled={busy} className="grid gap-4 rounded-xl border bg-card p-5">
        <legend className="px-1 font-semibold">{t("admissionStudent", { number: index + 1 })}</legend>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field name={id + "name"} error={fieldError(id + "name")} label={t("admissionStudentName")} minLength={2} maxLength={160} />
          <Field name={id + "identity"} error={fieldError(id + "identity")} label={t("admissionStudentIdentity")} minLength={4} maxLength={40} />
          <Field name={id + "birth"} error={fieldError(id + "birth")} type="date" label={t("admissionBirthDate")} {...dateLimits} />
          <label className="grid gap-1 text-sm">{t("admissionSection")}
            <select className="h-10 rounded-md border bg-background px-3 aria-invalid:border-destructive" name={id + "section"} defaultValue="" {...errorAttributes(id + "section", fieldError(id + "section"))}>
              <option value="">{t("admissionSectionPending")}</option>
              {options.map(section => <option key={section.id} value={section.id}>
                {[section.code, section.name, activePeriods.get(section.period_id ?? "")].filter(Boolean).join(" · ")}
              </option>)}
            </select>
            <FieldError name={id + "section"} message={fieldError(id + "section")} />
          </label>
          {!adult && <>
            <label className="grid gap-1 text-sm">{t("admissionRelationship")}
              <select className="h-10 rounded-md border bg-background px-3 aria-invalid:border-destructive" name={id + "relationship"} defaultValue="" required {...errorAttributes(id + "relationship", fieldError(id + "relationship"))}>
                <option value="" disabled>{t("admissionRelationshipSelect")}</option>
                {([
                  ["father", "Padre"],
                  ["mother", "Madre"],
                  ["sibling", "Hermano"],
                  ["legalGuardian", "Tutor legal"],
                ] as const).map(([relationship, value]) => <option key={relationship} value={value}>
                  {t(`admissionRelationship_${relationship}`)}
                </option>)}
              </select>
              <FieldError name={id + "relationship"} message={fieldError(id + "relationship")} />
            </label>
            <label className="grid gap-1 text-sm">{t("admissionEvidence")}<Input disabled /></label>
          </>}
        </div>
        {!adult && students.length > 1 && <Button className="justify-self-start" type="button" variant="outline" onClick={() => setStudents(current => current.filter(item => item !== id))}>{t("admissionRemoveStudent")}</Button>}
      </fieldset>)}
      {!adult && students.length < 10 && <Button className="justify-self-start" type="button" variant="outline" disabled={busy} onClick={() => setStudents(current => [...current, crypto.randomUUID()])}>{t("admissionAddStudent")}</Button>}
      <div className="grid gap-1">
        <label className="flex items-start gap-2"><input className="mt-1" type="checkbox" name="verified" required disabled={busy} {...errorAttributes("verified", fieldError("verified"))} />{t(adult ? "admissionVerifyAdult" : "admissionVerifyFamily")}</label>
        <FieldError name="verified" message={fieldError("verified")} />
      </div>
      <PendingButton className="justify-self-start" type="submit" pending={busy} pendingAction="saving">{t("admissionSubmit")}</PendingButton>
    </form>}
  </section>
}

function errorAttributes(name: string, error?: string) {
  return { "aria-invalid": error ? true : undefined, "aria-describedby": error ? `${name}-error` : undefined }
}

function FieldError({ name, message }: { name: string; message?: string }) {
  return message ? <span role="alert" id={`${name}-error`} className="text-sm text-destructive">{message}</span> : null
}

function Field({ label, error, ...props }: { label: string; error?: string; name: string; type?: string; minLength?: number; maxLength?: number; min?: string; max?: string }) {
  const id = `${props.name}-input`
  return <div className="grid gap-1 text-sm">
    <label htmlFor={id}>{label}</label>
    <Input id={id} required {...props} {...errorAttributes(props.name, error)} />
    <FieldError name={props.name} message={error} />
  </div>
}
