import { useEffect, useId, useState } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { Link } from "react-router-dom"
import { useTranslation } from "react-i18next"
import { Input } from "@workspace/ui/components/input"
import { Button } from "@workspace/ui/components/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@workspace/ui/components/dialog"
import { PendingButton } from "../../components/PendingButton"
import { browserAuth } from "../../services/auth"

export function EnrollmentActivationPage() {
  const { t } = useTranslation("students")
  const [token] = useState(() => window.location.hash.slice(1))
  const [mismatch, setMismatch] = useState(false)
  const [privacyAccepted, setPrivacyAccepted] = useState(false)
  const [privacyOpen, setPrivacyOpen] = useState(false)
  const [reachedPrivacyEnd, setReachedPrivacyEnd] = useState(false)
  useEffect(() => {
    window.history.replaceState(window.history.state, "", window.location.pathname)
  }, [])
  const activation = useMutation({
    mutationFn: async (password: string) => {
      const response = await browserAuth.activateEnrollment({ token, password, privacy_accepted: true })
      if (!response.ok) throw new Error(String(response.status))
    },
  })
  const valid = /^[a-f0-9]{32}\.[a-f0-9]{64}$/.test(token)
  const pageId = useId()
  const account = useQuery({
    queryKey: ["enrollment-activation-name", pageId],
    queryFn: () => browserAuth.enrollmentActivationName(token),
    enabled: valid && !activation.isSuccess,
    retry: false,
    staleTime: Infinity,
    gcTime: 0,
  })
  return <main className="mx-auto mt-12 max-w-lg space-y-5 px-5">
    <h1 className="text-2xl font-semibold">{t("activateEnrollment")}</h1>
    {account.data && <div className="space-y-1"><p className="text-lg font-medium">{account.data.name}</p>{account.data.login_email && <p className="text-sm text-muted-foreground">{t("activationLoginEmail")}: <strong>{account.data.login_email}</strong></p>}</div>}
    {activation.isSuccess ? <p role="status">{t("activationSuccess")}</p>
      : !valid || account.error?.message === "400" ? <p role="alert">{t("activationInvalid")}</p>
      : account.isPending ? <p role="status">{t("common:loading")}</p>
      : account.isError ? <p role="alert">{t("activationUnavailable")}</p>
      : <form className="grid gap-4" onSubmit={event => {
        event.preventDefault()
        if (!privacyAccepted || activation.isPending) return
        const fields = new FormData(event.currentTarget)
        const password = String(fields.get("password"))
        const different = password !== fields.get("confirm")
        setMismatch(different)
        if (!different) activation.mutate(password)
      }}>
        <label className="grid gap-1">{t("newPassword")}<Input name="password" type="password" autoComplete="new-password" required minLength={12} maxLength={72} /></label>
        <label className="grid gap-1">{t("confirmNewPassword")}<Input name="confirm" type="password" autoComplete="new-password" required minLength={12} maxLength={72} /></label>
        {mismatch && <p role="alert">{t("activationMismatch")}</p>}
        {activation.isError && <p role="alert">{t(activation.error.message === "400" ? "activationInvalid" : activation.error.message === "422" ? "activationPasswordRejected" : "activationUnavailable")}</p>}
        <section className="space-y-3 rounded-lg border bg-card p-4 text-sm" aria-labelledby="activation-privacy">
          <h2 id="activation-privacy" className="font-semibold">{t("activationPrivacyTitle")}</h2>
          <label className="flex items-start gap-2">
            <input className="mt-1" type="checkbox" aria-haspopup="dialog" required checked={privacyAccepted} disabled={activation.isPending} onChange={event => {
              if (event.target.checked) {
                setReachedPrivacyEnd(false)
                setPrivacyOpen(true)
              } else {
                setPrivacyAccepted(false)
              }
            }} />
            {t("activationPrivacyAccept")}
          </label>
        </section>
        <PendingButton type="submit" pending={activation.isPending} disabled={!privacyAccepted}>{t("activateEnrollment")}</PendingButton>
      </form>}
    <Dialog open={privacyOpen} onOpenChange={setPrivacyOpen}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{t("activationPrivacyTitle")}</DialogTitle>
          <DialogDescription>{t("activationPrivacyScroll")}</DialogDescription>
        </DialogHeader>
        <div
          role="region"
          aria-label={t("activationPrivacyTitle")}
          tabIndex={0}
          className="flex max-h-[35dvh] flex-col gap-4 overflow-y-auto rounded-md border p-4 text-sm"
          ref={element => {
            if (element && element.scrollHeight <= element.clientHeight + 1) setReachedPrivacyEnd(true)
          }}
          onScroll={({ currentTarget }) => {
            const { scrollTop, clientHeight, scrollHeight } = currentTarget
            if (scrollTop + clientHeight >= scrollHeight - 1) setReachedPrivacyEnd(true)
          }}
        >
          <p>{t("activationPrivacyNotice")}</p>
          <p>{t("activationPrivacyData")}</p>
          <p>{t("activationPrivacyAccess")}</p>
          <p>{t("activationPrivacyRequired")}</p>
          <a className="underline" href="https://pgrweb.go.cr/DOCS/NORMAS/1/VIGENTE/L/2010-2019/2010-2014/2011/1153F/DCEF7.HTML" target="_blank" rel="noreferrer">
            {t("activationPrivacyLaw")}
          </a>
        </div>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={() => setPrivacyOpen(false)}>{t("common:cancel")}</Button>
          <Button type="button" disabled={!reachedPrivacyEnd} onClick={() => {
            setPrivacyAccepted(true)
            setPrivacyOpen(false)
          }}>{t("activationPrivacyConfirm")}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
    <Link className="underline" to="/">{t("common:signIn")}</Link>
  </main>
}
