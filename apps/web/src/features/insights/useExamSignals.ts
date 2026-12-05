import { useCallback, useEffect, useRef } from "react"
import { eventSchema, root, write } from "../../services/insights"

type Kind = "heartbeat" | "online" | "offline" | "visible" | "hidden" |
  "focus" | "blur" | "fullscreen_enter" | "fullscreen_exit" |
  "technical_error" | "autosave_failed"
type Signal = { client_event_id: string; kind: Kind; reported_at: string; error_code?: "network" | "timeout" | "conflict" | "unknown" }

export function useExamSignals(institution: string, attemptId: string, token: string, enabled: boolean) {
  const pending = useRef<Signal[]>([])
  const sending = useRef(false)
  const flush = useCallback(async () => {
    if (sending.current || !navigator.onLine || !enabled) return
    sending.current = true
    try {
      while (pending.current.length && navigator.onLine) {
        const signal = pending.current[0]
        await write(`${root(institution)}/monitoring/attempts/${attemptId}/events`, token, eventSchema, signal)
        pending.current.shift()
      }
    } catch {
      // A later connection or heartbeat retries. The browser signal is never treated as proof.
    } finally {
      sending.current = false
    }
  }, [institution, attemptId, token, enabled])
  const report = useCallback((kind: Kind, error_code?: Signal["error_code"]) => {
    if (!enabled) return
    const signal: Signal = { client_event_id: crypto.randomUUID(), kind, reported_at: new Date().toISOString() }
    if (error_code) signal.error_code = error_code
    if (pending.current.length >= 20) pending.current.shift()
    pending.current.push(signal)
    void flush()
  }, [enabled, flush])
  useEffect(() => {
    if (!enabled) return
    report("online")
    const online = () => { report("online"); void flush() }
    const offline = () => report("offline")
    const visibility = () => report(document.visibilityState === "visible" ? "visible" : "hidden")
    const focus = () => report("focus")
    const blur = () => report("blur")
    const fullscreen = () => report(document.fullscreenElement ? "fullscreen_enter" : "fullscreen_exit")
    window.addEventListener("online", online)
    window.addEventListener("offline", offline)
    window.addEventListener("focus", focus)
    window.addEventListener("blur", blur)
    document.addEventListener("visibilitychange", visibility)
    document.addEventListener("fullscreenchange", fullscreen)
    const heartbeat = window.setInterval(() => { report("heartbeat"); void flush() }, 15000)
    return () => {
      window.clearInterval(heartbeat)
      window.removeEventListener("online", online)
      window.removeEventListener("offline", offline)
      window.removeEventListener("focus", focus)
      window.removeEventListener("blur", blur)
      document.removeEventListener("visibilitychange", visibility)
      document.removeEventListener("fullscreenchange", fullscreen)
    }
  }, [enabled, report, flush])
  return report
}
