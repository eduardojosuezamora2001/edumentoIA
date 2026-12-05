import { StatusBadge } from "../../components/StatusBadge"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { analyticsSchema, read, root } from "../../services/insights"

const card = "rounded-lg border border-border p-4"

export function AnalyticsPanel({ institution, group, token }: { institution: string; group: string; token: string }) {
  const { t } = useTranslation("insights")
  const result = useQuery({
    queryKey: ["analytics", institution, group],
    queryFn: () => read(`${root(institution)}/analytics/groups/${group}`, token, analyticsSchema),
  })
  if (result.isPending) return <p role="status">{t("loading")}</p>
  if (result.isError) return <p role="alert">{t("requestError")}</p>
  const data = result.data
  const metrics = [
    ["enrolled", data.enrolled], ["assessments", data.assessments],
    ["studentsWithAttempts", data.students_with_attempts],
    ["releasedResults", data.released_results],
    ["averageResult", data.average_released_percent === null ? "—" : `${data.average_released_percent}%`],
    ["deliveryRate", data.delivery_rate_percent === null ? "—" : `${data.delivery_rate_percent}%`],
  ] as const
  const maximum = Math.max(1, ...Object.values(data.result_distribution))
  return <div className="flex flex-col gap-4">
    <section className={card} aria-labelledby="analytics-heading">
      <h2 id="analytics-heading" className="text-xl font-semibold">{t("analyticsTitle")}</h2>
      <p className="mt-1 text-sm text-muted-foreground">{t("analyticsScope")}</p>
      <dl className="mt-4 grid grid-cols-2 gap-4 border-t border-border pt-4 sm:grid-cols-3">
        {metrics.map(([label, value]) => <div key={label}><dt className="text-sm text-muted-foreground">{t(label)}</dt><dd className="mt-1 text-2xl font-medium tabular-nums">{value}</dd></div>)}
      </dl>
    </section>
    <div className="grid gap-4 lg:grid-cols-2">
      <section className={card} aria-labelledby="distribution-heading"><h3 id="distribution-heading" className="font-semibold">{t("resultDistribution")}</h3><p className="mt-1 text-sm text-muted-foreground">{t("distributionNotice")}</p>
        <div className="mt-4 flex flex-col gap-3">{Object.entries(data.result_distribution).map(([range, count]) => <div key={range} className="grid grid-cols-[4rem_1fr_2rem] items-center gap-3 text-sm"><span>{range}%</span><progress className="h-2 w-full accent-primary" value={count} max={maximum} aria-label={`${range}%: ${count}`} /><span className="text-right tabular-nums">{count}</span></div>)}</div>
      </section>
      <section className={card} aria-labelledby="attendance-heading"><h3 id="attendance-heading" className="font-semibold">{t("attendance")}</h3><dl className="mt-4 flex flex-col gap-3">{["present", "absent", "late"].map((status) => <div key={status} className="flex justify-between border-b border-border pb-2 text-sm"><dt><StatusBadge status={status}>{t(`attendance_${status}`)}</StatusBadge></dt><dd className="tabular-nums">{data.attendance[status] ?? 0}</dd></div>)}</dl></section>
    </div>
    <section className={card} aria-labelledby="trend-heading"><h3 id="trend-heading" className="font-semibold">{t("performanceTrend")}</h3>{data.monthly_released_average.length ? <ul className="mt-3 divide-y divide-border">{data.monthly_released_average.map((row) => <li key={row.month} className="flex justify-between py-2 text-sm"><span>{row.month} · {row.count} {t("resultsCount")}</span><strong className="tabular-nums">{row.average_percent}%</strong></li>)}</ul> : <p className="mt-3 text-sm text-muted-foreground">{t("emptyResults")}</p>}</section>
  </div>
}
