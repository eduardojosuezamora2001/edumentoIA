import { useMutation, useQuery } from "@tanstack/react-query"
import { z } from "zod"
import { useParams } from "react-router-dom"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { PendingButton } from "../../components/PendingButton"
import { useAuth } from "../auth/provider"
import { contextOptions } from "./directory"
import { api, ApiError } from "../../services/http"

const onboardingResult = z.object({
  id: z.guid(),
  role: z.literal("teacher"),
  login_email: z.string().email(),
  status: z.enum(["pending_email", "email_sent", "email_failed"]),
  email_status: z.enum(["sent", "failed", "unconfigured"]),
})

export function TemporaryTeacherRegistrationPage() {
  const { t } = useTranslation()
  const { session } = useAuth()
  const { organizationId } = useParams()
  const userId = session?.user.id ?? ""
  const context = useQuery({ ...contextOptions(userId), enabled: !!userId })
  const organization = context.data?.organizations.find(item => item.id === organizationId && item.can_register_teachers)
  const mutation = useMutation({
    mutationFn: async (form: FormData) => {
      if (!organization) throw new Error("forbidden")
      const payload = {
        full_name: String(form.get("full_name") ?? ""),
        identity_number: String(form.get("identity_number") ?? ""),
        birth_date: String(form.get("birth_date") ?? ""),
        personal_email: String(form.get("personal_email") ?? ""),
      }
      return api(
        `/organizations/${organization.id}/temporary-teachers`,
        userId,
        onboardingResult,
        { method: "POST", body: JSON.stringify(payload) },
      )
    },
  })
  const retryEmail = useMutation({
    mutationFn: async (onboardingId: string) => {
      if (!organization) throw new Error("forbidden")
      return api(
        `/organizations/${organization.id}/temporary-teachers/${onboardingId}/resend`,
        userId,
        onboardingResult,
        { method: "POST" },
      )
    },
  })
  const result = retryEmail.data ?? mutation.data

  return <main className="mx-auto w-full max-w-3xl space-y-6 p-6">
    <header className="space-y-2">
      <p className="text-sm font-medium text-muted-foreground">{organization?.name ?? "Ministerio de Educación Pública"}</p>
      <h1 className="text-3xl font-bold">{t("temporaryTeachers.title")}</h1>
      <p className="text-muted-foreground">{t("temporaryTeachers.description")}</p>
    </header>

    {context.isPending ? <p role="status">{t("loading")}</p>
      : context.isError ? <p role="alert" className="rounded-lg border p-4">{t("temporaryTeachers.contextError")}</p>
      : !organization ? <p role="alert" className="rounded-lg border p-4">{t("temporaryTeachers.noPermission")}</p>
      : result ? <section className="space-y-4 rounded-xl border bg-card p-6" aria-live="polite">
        <div>
          <h2 className="text-xl font-semibold">{t("temporaryTeachers.successTitle")}</h2>
          <p className="mt-1 text-muted-foreground">{t("temporaryTeachers.successDescription")}</p>
        </div>
        <dl className="grid gap-2 rounded-lg bg-muted/50 p-4 sm:grid-cols-[auto_1fr]">
          <dt className="font-medium">{t("temporaryTeachers.loginEmail")}</dt><dd className="break-all">{result.login_email}</dd>
          <dt className="font-medium">{t("temporaryTeachers.requestedRole")}</dt><dd>{t("temporaryTeachers.role")}</dd>
          <dt className="font-medium">{t("temporaryTeachers.personalEmail")}</dt><dd>{t("temporaryTeachers.personalEmailSent")}</dd>
          <dt className="font-medium">{t("temporaryTeachers.emailStatus")}</dt><dd>{t(`temporaryTeachers.${result.email_status === "sent" ? "emailSent" : result.email_status === "failed" ? "emailFailed" : "emailUnconfigured"}`)}</dd>
        </dl>
        {result.email_status !== "sent" && <PendingButton type="button" variant="outline" pending={retryEmail.isPending} onClick={() => retryEmail.mutate(result.id)}>{t("temporaryTeachers.resend")}</PendingButton>}
        {retryEmail.isError && <p role="alert" className="text-destructive">{retryEmail.error instanceof ApiError && retryEmail.error.status === 429 ? t("temporaryTeachers.resendWait") : t("temporaryTeachers.error")}</p>}
        {retryEmail.isSuccess && retryEmail.data.email_status === "sent" && <p role="status">{t("temporaryTeachers.resendSent")}</p>}
        <Button type="button" variant="outline" onClick={() => { mutation.reset(); retryEmail.reset() }}>{t("temporaryTeachers.registerAnother")}</Button>
      </section>
      : <form className="grid gap-5 rounded-xl border bg-card p-6" onSubmit={event => {
        event.preventDefault()
        mutation.mutate(new FormData(event.currentTarget))
      }}>
        <div className="rounded-lg border bg-muted/40 p-4 text-sm">
          <p><strong>{t("temporaryTeachers.requestedRole")}:</strong> {t("temporaryTeachers.role")}</p>
          <p className="mt-1">{t("temporaryTeachers.loginDescription")}</p>
          <p className="mt-1">{t("temporaryTeachers.accessDescription")}</p>
        </div>
        <label className="grid gap-2">{t("temporaryTeachers.fullName")}<Input name="full_name" autoComplete="name" minLength={2} maxLength={160} required /></label>
        <label className="grid gap-2">{t("temporaryTeachers.identity")}<Input name="identity_number" autoComplete="off" minLength={4} maxLength={40} required /></label>
        <label className="grid gap-2">{t("temporaryTeachers.birthDate")}<Input name="birth_date" type="date" required max={new Date(new Date().setFullYear(new Date().getFullYear() - 18)).toISOString().slice(0, 10)} /></label>
        <label className="grid gap-2">{t("temporaryTeachers.personalEmail")}<Input name="personal_email" type="email" autoComplete="email" maxLength={254} required /></label>
        {mutation.isError && <p role="alert" className="text-destructive">{mutation.error instanceof ApiError && mutation.error.status === 409 ? t("temporaryTeachers.duplicate") : mutation.error instanceof ApiError && mutation.error.status === 403 ? t("temporaryTeachers.forbidden") : t("temporaryTeachers.error")}</p>}
        <PendingButton type="submit" pending={mutation.isPending} disabled={!organization}>{t("temporaryTeachers.create")}</PendingButton>
      </form>}
  </main>
}
