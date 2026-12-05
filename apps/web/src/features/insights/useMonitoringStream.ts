import { useEffect, useState } from "react"
import { authenticatedFetch } from "../../services/authenticated-fetch"
import { monitorSchema, type Monitor, root } from "../../services/insights"

export function useMonitoringStream(
  institution: string,
  activityId: string,
  token: string,
  onSnapshot: (value: Monitor) => void
) {
  const [connection, setConnection] = useState<"connecting" | "live" | "retrying">("connecting")
  useEffect(() => {
    if (!activityId || !token) return
    const controller = new AbortController()
    let timer: number | undefined
    async function connect() {
      try {
        const response = await authenticatedFetch(
          `${root(institution)}/monitoring/activities/${activityId}/stream`,
          token,
          { signal: controller.signal }
        )
        if (!response.ok || !response.body) throw new Error("Stream unavailable")
        const reader = response.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ""
        while (!controller.signal.aborted) {
          const { done, value } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })
          let boundary = buffer.indexOf("\n\n")
          while (boundary !== -1) {
            const message = buffer.slice(0, boundary)
            buffer = buffer.slice(boundary + 2)
            if (message.startsWith("event: snapshot\n")) {
              const line = message.split("\n").find((part) => part.startsWith("data: "))
              if (line) {
                onSnapshot(monitorSchema.parse(JSON.parse(line.slice(6))))
                setConnection("live")
              }
            }
            boundary = buffer.indexOf("\n\n")
          }
        }
      } catch {
        // The authenticated REST query remains available while the stream retries.
      }
      if (!controller.signal.aborted) {
        setConnection("retrying")
        timer = window.setTimeout(() => void connect(), 3000)
      }
    }
    void connect()
    return () => {
      controller.abort()
      if (timer) window.clearTimeout(timer)
    }
  }, [institution, activityId, token, onSnapshot])
  return connection
}
