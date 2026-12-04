import { env } from "../../env"

export async function authenticatedFetch(path: string, userId: string, init?: RequestInit) {
  const headers = new Headers(init?.headers)
  headers.set("X-EduMentor-Request", "1")
  headers.set("X-EduMentor-User", userId)
  const response = await fetch(`${env.VITE_API_URL}/api/v1${path}`, {
    ...init,
    headers: Object.fromEntries(headers),
    credentials: "include",
    cache: "no-store",
  })
  if (response.status === 401 || response.status === 409) {
    window.dispatchEvent(new Event("edumentor:session-changed"))
  }
  return response
}
