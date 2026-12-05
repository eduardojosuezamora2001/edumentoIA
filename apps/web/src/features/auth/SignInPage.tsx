import { PendingButton } from "../../components/PendingButton"
import { useRef, useState, type FormEvent } from "react"
import { useLocation } from "react-router-dom"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { BrandMark } from "../../components/BrandMark"
import { browserAuth } from "../../services/auth"
import { Notice } from "../../components/RequestFeedback"
import { Preferences } from "../../components/WorkspacePreferences"

const inputClass = "w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
const panelClass = "rounded-lg border border-border bg-card p-5"

export function SignInPage() {
  const { t } = useTranslation()
  const adminLogin = useLocation().pathname === "/admin"
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [usePassword, setUsePassword] = useState(adminLogin)
  const [sent, setSent] = useState(false)
  const [error, setError] = useState(false)
  const [pending, setPending] = useState(false)
  const submitting = useRef(false)
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (submitting.current) return
    if (!z.email().safeParse(email).success || (usePassword && !password)) { setError(true); return }
    submitting.current = true
    setPending(true)
    setError(false)
    setSent(false)
    try {
      const result = usePassword
        ? await browserAuth.signInWithPassword({ email, password })
        : await browserAuth.signInWithOtp({ email })
      if (result.error) throw result.error
      setSent(!usePassword)
    } catch {
      setError(true)
    } finally {
      setPassword("")
      submitting.current = false
      setPending(false)
    }
  }
  return <main className="mx-auto grid min-h-svh max-w-5xl content-center gap-5 p-4 sm:p-8 md:grid-cols-2 md:items-stretch md:gap-8">
    <div className="folio-band flex flex-col justify-center gap-3 rounded-xl border bg-folio-jade p-6 text-folio-jade-ink sm:p-9">
      <BrandMark className="text-4xl" />
      <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">EduMentor <small>AI</small></h1>
      <p className="max-w-sm text-base">{t("workspaceDescription")}</p>
    </div>
    <div className="grid gap-4">
    <section className={panelClass}>
      <h2 className="mb-2 text-xl font-medium">{adminLogin ? t("adminSignIn") : t("signIn")}</h2>
      <p className="mb-5 text-sm text-muted-foreground">{adminLogin ? t("adminSignInHint") : usePassword ? t("passwordSignInHint") : t("signInHint")}</p>
      <form className="flex flex-col gap-4" onSubmit={submit}>
        <label className="text-sm">{t("email")}<input className={inputClass} type="email" required readOnly={pending} value={email} onChange={event => setEmail(event.target.value)} /></label>
        {!adminLogin && <label className="flex items-center gap-2 text-sm"><input type="checkbox" disabled={pending} checked={usePassword} onChange={event => { setUsePassword(event.target.checked); setPassword(""); setError(false); setSent(false) }} />{t("signInWithPassword")}</label>}
        {usePassword && <label className="text-sm">{t("password")}<input className={inputClass} type="password" autoComplete="current-password" required readOnly={pending} value={password} onChange={event => setPassword(event.target.value)} /></label>}
        <PendingButton type="submit" pending={pending} pendingAction={usePassword ? "signingIn" : "sending"}>{usePassword ? t("signIn") : t("sendLink")}</PendingButton>
      </form>
      {error && <Notice error>{t("requestError")}</Notice>}{sent && <Notice>{t("linkSent")}</Notice>}
    </section><Preferences/></div>
  </main>
}
