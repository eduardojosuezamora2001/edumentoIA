import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { ApiError } from "../../services/http"
import { read, root, usageSchema } from "../../services/insights"

const control = "min-h-11 rounded-md border border-input bg-background px-3 py-2 text-foreground"

export function UsagePanel({ institution, token }: { institution: string; token: string }) {
  const { t } = useTranslation("insights")
  const today = new Date().toISOString().slice(0, 10)
  const [since, setSince] = useState(today)
  const [until, setUntil] = useState(today)
  const usage = useQuery({
    queryKey: ["usage", institution, since, until],
    queryFn: () => read(`${root(institution)}/operations/usage?since=${since}&until=${until}`, token, usageSchema),
  })
  return <section className="rounded-lg border border-border p-4" aria-labelledby="usage-heading">
    <h2 id="usage-heading" className="text-xl font-semibold">{t("usageTitle")}</h2><p className="mt-1 text-sm text-muted-foreground">{t("usageDescription")}</p>
    <div className="mt-4 flex flex-wrap gap-3"><label className="flex flex-col gap-1 text-sm">{t("since")}<input className={control} type="date" value={since} max={until} onChange={(event) => setSince(event.target.value)} /></label><label className="flex flex-col gap-1 text-sm">{t("until")}<input className={control} type="date" value={until} min={since} onChange={(event) => setUntil(event.target.value)} /></label></div>
    {usage.isPending ? <p role="status" className="mt-4">{t("loading")}</p> : usage.isError ? <p role="alert" className="mt-4">{usage.error instanceof ApiError && usage.error.status === 403 ? t("usageDenied") : t("requestError")}</p> : <>
      <dl className="mt-4 grid grid-cols-2 gap-4 border-t border-border pt-4 sm:grid-cols-3">{[
        ["providerRequests", usage.data.provider_requests], ["inputTokens", usage.data.input_tokens], ["outputTokens", usage.data.output_tokens],
        ["documentJobs", usage.data.document_jobs], ["documentFailures", usage.data.document_failures], ["storageBytes", usage.data.storage_bytes.toLocaleString()],
      ].map(([label, value]) => <div key={label}><dt className="text-sm text-muted-foreground">{t(String(label))}</dt><dd className="mt-1 text-xl font-medium tabular-nums">{value}</dd></div>)}</dl>
      <p className="mt-4 text-sm">{t("dailyQuota")}: {usage.data.quota_calls_today}/{usage.data.quota_call_limit} · {t("reservedTokens")}: {usage.data.reserved_tokens}/{usage.data.quota_token_limit}</p>
      <p className="mt-2 text-sm">{t("estimatedCost")}: {usage.data.estimated_provider_cost_usd === null ? t("costUnconfigured") : `$${usage.data.estimated_provider_cost_usd.toFixed(4)} USD`}</p>
      <p className="mt-2 text-sm text-muted-foreground">{t("documentLatency")}: {usage.data.document_processing_p95_seconds === null ? "—" : `${usage.data.document_processing_p95_seconds} s`}</p>
      <p className="mt-2 text-sm text-muted-foreground">{t("usageCaveat")}</p>
    </>}
  </section>
}
