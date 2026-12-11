import { z } from "zod"
import { env } from "../env"

const sessionSchema = z.object({
  user: z.object({ id: z.guid(), email: z.string().nullable() }),
})
export type BrowserSession = z.infer<typeof sessionSchema>
export const sessionChanged = "edumentor:session-changed"

async function authRequest(path: string, body?: object) {
  return fetch(`${env.VITE_API_URL}/api/v1/auth/${path}`, {
    method: body ? "POST" : "GET",
    credentials: "include",
    cache: "no-store",
    headers: body ? {
      "Content-Type": "application/json",
      "X-EduMentor-Request": "1",
    } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
}

async function submit(path: string, body: object, changesSession = false) {
  try {
    const response = await authRequest(path, body)
    if (!response.ok) return { error: true }
    if (changesSession) window.dispatchEvent(new Event(sessionChanged))
    return { error: false }
  } catch {
    return { error: true }
  }
}

export const browserAuth = {
  signInWithPassword: (body: { email: string; password: string }) => submit("password", body, true),
  async activateEnrollment(body: { token: string; password: string; privacy_accepted: true }) {
    const response = await authRequest("activate-enrollment", body)
    return response.status === 400 ? authRequest("activate-mep-teacher", body) : response
  },
  async enrollmentActivationName(token: string) {
    const response = await authRequest("enrollment-activation-name", { token })
    if (response.ok) return { ...z.object({ name: z.string() }).parse(await response.json()), login_email: null }
    if (response.status !== 400) throw new Error(String(response.status))
    const mepResponse = await authRequest("mep-teacher-activation-name", { token })
    if (!mepResponse.ok) throw new Error(String(mepResponse.status))
    return z.object({ name: z.string(), login_email: z.string().email() }).parse(await mepResponse.json())
  },
  signOut: () => submit("logout", {}, true),
  async getSession() {
    const response = await authRequest("session")
    if (response.status === 401) return null
    if (!response.ok) throw new Error("Session unavailable")
    return sessionSchema.parse(await response.json())
  },
}

export function clearLegacySession() {
  if (!env.VITE_SUPABASE_URL) return
  const key = `sb-${new URL(env.VITE_SUPABASE_URL).hostname.split(".")[0]}-auth-token`
  try {
    window.sessionStorage.removeItem(key)
  } catch {
    // Storage can be disabled by browser policy.
  }
}
