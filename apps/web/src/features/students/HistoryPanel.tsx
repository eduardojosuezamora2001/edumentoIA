import { StatusBadge } from "../../components/StatusBadge"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { api, ApiError } from "../institutional/api"

const totals = z.object({ present: z.number(), absent: z.number(), late: z.number(), justified: z.number() })
const enrollment = z.object({
  enrollment_id: z.guid(), group_id: z.guid(), group_code: z.string(), program_name: z.string(), level_name: z.string().nullable(), subject_name: z.string(), period_name: z.string(), status: z.string(), started_at: z.string(), ended_at: z.string().nullable(), attendance: totals, published_grades: z.number(), result_percent: z.union([z.string(), z.number()]).nullable(),
})
const historySchema = z.object({ record_id: z.guid(), display_name: z.string(), status: z.string(), enrollments: z.array(enrollment) })

export function HistoryPanel({ institutionId, recordId, token }: { institutionId: string; recordId: string; token: string }) {
  const { t } = useTranslation("students")
  const history = useQuery({ queryKey: ["student-history", institutionId, recordId], queryFn: () => api(`/institutions/${institutionId}/students/${recordId}/history`, token, historySchema) })
  return <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="student-history-heading"><h2 id="student-history-heading" className="mb-3 text-lg font-medium">{t("history")}</h2>
    {history.isPending ? <p role="status">{t("loading")}</p> : history.isError ? <p role="alert" className="text-sm text-destructive">{history.error instanceof ApiError && history.error.status === 403 ? t("error_403") : t("requestError")}</p> : history.data.enrollments.length ? <ol className="space-y-3">{history.data.enrollments.map(row => <li key={row.enrollment_id} className="rounded-md border border-border p-4"><h3 className="font-medium">{[row.program_name, row.level_name, row.subject_name].filter(Boolean).join(' · ')}</h3><p className="text-sm text-muted-foreground">{row.period_name} · {row.group_code} · {t(`status_${row.status}`, row.status)}</p><dl className="mt-3 grid grid-cols-2 gap-2 text-sm sm:grid-cols-4"><div><dt>{t("attendance")}</dt><dd>{t("attendance_present")}: <StatusBadge status="present">{row.attendance.present}</StatusBadge></dd></div><div><dt>{t("attendance_absent")}</dt><dd><StatusBadge status="absent">{row.attendance.absent}</StatusBadge></dd></div><div><dt>{t("attendance_late")}</dt><dd><StatusBadge status="late">{row.attendance.late}</StatusBadge></dd></div><div><dt>{t("publishedGradeCount")}</dt><dd>{row.published_grades}</dd></div></dl><p className="mt-2 text-sm">{t("resultLabel")}: {row.result_percent === null ? t("resultPending") : `${String(row.result_percent)}%`}</p></li>)}</ol> : <p role="status">{t("emptyHistory")}</p>}
  </section>
}
