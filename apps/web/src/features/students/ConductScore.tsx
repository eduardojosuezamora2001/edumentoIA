import { useTranslation } from "react-i18next"
import { StatusBadge } from "../../components/StatusBadge"

type ConductEntry = { occurred_at: string; reference_points: number }
type Enrollment = { group: string; year: number; status: string }

function gradeFromGroup(group: string): number | null {
  const match = group.match(/(?:^|[-\s])(\d{1,2})[-.]\d+(?:$|\s)/)
  return match ? Number(match[1]) : null
}

function yearInCostaRica(value: string): number | null {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return null
  return Number(new Intl.DateTimeFormat("en", {
    year: "numeric", timeZone: "America/Costa_Rica",
  }).format(date))
}

export function ConductScore({ enrollments, reports, sections = [] }: {
  enrollments: Enrollment[]
  reports: ConductEntry[]
  sections?: string[]
}) {
  const { t } = useTranslation("students")
  const activeEnrollments = enrollments.filter(row => row.status === "active")
  const year = Math.max(...(activeEnrollments.length ? activeEnrollments : enrollments).map(row => row.year))
  if (!Number.isFinite(year)) return null

  const candidates = enrollments.filter(row => row.year === year)
  const grade = [...candidates.map(row => gradeFromGroup(row.group)), ...sections.map(gradeFromGroup)]
    .find((value): value is number => value !== null)
  if (grade === undefined) return null

  const minimum = grade >= 10 && grade <= 12 ? 70 : 65
  const deduction = reports.reduce((total, report) =>
    yearInCostaRica(report.occurred_at) === year ? total + report.reference_points : total, 0)
  const score = Math.max(0, 100 - deduction)
  const status = score < minimum ? "conduct_failed" : score < minimum + 10 ? "conduct_warning" : "conduct_passed"
  const statusLabel = score < minimum ? t("conduct.failed")
    : score < minimum + 10 ? t("conduct.warning") : t("conduct.good")

  return <div className="flex flex-wrap items-center gap-2" aria-label={t("conduct.scoreLabel")}>
    <StatusBadge status={status}>
      {t("conduct.score", { score })} · {statusLabel}
    </StatusBadge>
    <span className="text-sm text-muted-foreground">{t("conduct.minimum", { minimum })}</span>
  </div>
}
