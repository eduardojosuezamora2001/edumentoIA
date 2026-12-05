import { type ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { ApiError } from "../services/http"

export function Notice({ children, error = false }: { children: ReactNode; error?: boolean }) {
  return <p role={error ? "alert" : "status"} className={error ? "text-sm text-destructive" : "text-sm text-muted-foreground"}>{children}</p>
}
export function Failure({ error }: { error: unknown }) {
  const { t } = useTranslation()
  if (!error) return null
  const key = error instanceof ApiError ? error.status === 403 ? "forbidden" : error.status === 401 ? "unauthorized" : "requestError" : "requestError"
  return <Notice error>{t(key)}</Notice>
}
