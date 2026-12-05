import { createContext, useContext, useEffect, useState, type ReactNode } from "react"
import { useQueryClient } from "@tanstack/react-query"
import { browserAuth, clearLegacySession, sessionChanged, type BrowserSession } from "../../services/auth"

type AuthState = { session: BrowserSession | null; loading: boolean }
const initialState: AuthState = { session: null, loading: true }
const AuthContext = createContext<AuthState>(initialState)

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [state, setState] = useState(initialState)

  useEffect(() => {
    let generation = 0
    let previousUser: string | undefined
    async function reload() {
      const current = ++generation
      let session: BrowserSession | null
      try {
        session = await browserAuth.getSession()
      } catch {
        // Preserve the current identity across a transient service failure.
        if (current === generation) setState(old => ({ ...old, loading: false }))
        return
      }
      if (current !== generation) return
      if (previousUser !== session?.user.id) {
        previousUser = session?.user.id
        queryClient.clear()
      }
      setState({ session, loading: false })
    }

    clearLegacySession()
    const url = new URL(window.location.href)
    const code = url.searchParams.get("code")
    if (code) {
      url.searchParams.delete("code")
      window.history.replaceState(window.history.state, "", url)
      void browserAuth.exchangeCode(code).then(reload)
    } else {
      void reload()
    }
    window.addEventListener(sessionChanged, reload)
    window.addEventListener("focus", reload)
    return () => {
      generation++
      window.removeEventListener(sessionChanged, reload)
      window.removeEventListener("focus", reload)
    }
  }, [queryClient])

  return <AuthContext.Provider value={state}>{children}</AuthContext.Provider>
}

export function useAuth() {
  return useContext(AuthContext)
}
