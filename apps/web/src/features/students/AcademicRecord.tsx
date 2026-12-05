import { useTranslation } from "react-i18next"
import { z } from "zod"
import { StatusBadge } from "../../components/StatusBadge"
import { ApiError } from "../../services/http"

const enrollment = z.object({
  group_id: z.guid(), group: z.string(), period: z.string(), year: z.number(), status: z.string(),
  started_at: z.string(), ended_at: z.string().nullable(),
})
export const academicRecordSchema = z.object({
  record_id: z.guid(),
  institution_id: z.guid(),
  institution_name: z.string(),
  student_name: z.string(),
  enrollments: z.array(enrollment),
  attendance: z.array(z.object({ occurs_on: z.string(), status: z.enum(["present", "absent", "late"]), justified: z.boolean() })),
  grades: z.array(z.object({
    group_id: z.guid(), activity_id: z.guid(), activity_title: z.string(),
    points: z.coerce.string(), max_points: z.coerce.string(), recorded_at: z.string(),
  })),
  conduct: z.array(z.object({
    id: z.guid(), occurred_at: z.string(), category: z.string(), description: z.string(),
    proposed_action: z.string().nullable(), reference_points: z.number(),
  })),
  activities: z.array(z.object({ id: z.guid(), group_id: z.guid(), title: z.string(), kind: z.string(), due_at: z.string().nullable() })),
})

export function StudentRequestError({ error }: { error: unknown }) {
  const { t } = useTranslation("students")
  if (!error) return null
  return <p role="alert" className="text-sm text-destructive">
    {t(error instanceof ApiError ? `error_${error.status}` : "requestError", { defaultValue: t("requestError") })}
  </p>
}

export function AcademicRecord({ record, activities = false, canViewAttendance = true, canViewGrades = true }: {
  record: z.infer<typeof academicRecordSchema>
  activities?: boolean
  canViewAttendance?: boolean
  canViewGrades?: boolean
}) {
  const { t, i18n } = useTranslation("students")
  const date = (value: string) => new Intl.DateTimeFormat(i18n.language, {
    dateStyle: "medium", timeZone: "America/Costa_Rica",
  }).format(new Date(value.length === 10 ? `${value}T12:00:00Z` : value))
  const groups = new Map(record.enrollments.map(row => [row.group_id, row.group]))
  const periods = new Map<string, typeof record.enrollments>()
  for (const row of record.enrollments) {
    const key = `${row.year} · ${row.period}`
    const rows = periods.get(key)
    if (rows) rows.push(row)
    else periods.set(key, [row])
  }
  return <section className="grid gap-4 rounded-lg border bg-card p-4">
    <header><h2 className="text-lg font-semibold">{record.student_name}</h2><p>{record.institution_name}</p></header>
    <details open>
      <summary className="cursor-pointer font-semibold">{t("recordClasses")}</summary>
      {Array.from(periods, ([period, rows]) => <div key={period} className="mt-3">
        <h3 className="text-sm font-medium">{period}</h3>
        <ul className="divide-y">{rows.map(row => <li key={`${row.group_id}/${row.started_at}`} className="flex flex-wrap justify-between gap-2 py-2 text-sm">
          <span>{row.group} · {date(row.started_at)}{row.ended_at && ` – ${date(row.ended_at)}`}</span>
          <StatusBadge status={row.status}>{t(`status_${row.status}`, { defaultValue: row.status })}</StatusBadge>
        </li>)}</ul>
      </div>)}
      {!record.enrollments.length && <p className="text-sm text-muted-foreground">{t("recordEmpty")}</p>}
    </details>
    {activities && <details open>
      <summary className="cursor-pointer font-semibold">{t("recordActivities")}</summary>
      <ul className="divide-y">{record.activities.map(row => <li key={row.id} className="py-2 text-sm">
        {row.title} · {groups.get(row.group_id)} · {t(`classroom:${row.kind}`, { defaultValue: row.kind })}
        {row.due_at && ` · ${date(row.due_at)}`}
      </li>)}</ul>
      {!record.activities.length && <p className="text-sm text-muted-foreground">{t("recordEmpty")}</p>}
    </details>}
    <details>
      <summary className="cursor-pointer font-semibold">{t("grades")}</summary>
      {!canViewGrades ? <p>{t("gradesNotGranted")}</p> : <>
        <ul className="divide-y">{record.grades.map(row => <li key={`${row.activity_id}/${row.recorded_at}`} className="py-2 text-sm">
          {row.activity_title} · {groups.get(row.group_id)} · {date(row.recorded_at)} · {row.points} / {row.max_points}
        </li>)}</ul>
        {!record.grades.length && <p>{t("emptyGrades")}</p>}
      </>}
    </details>
    <details>
      <summary className="cursor-pointer font-semibold">{t("attendance")}</summary>
      {!canViewAttendance ? <p>{t("attendanceNotGranted")}</p> : <>
        <ul className="divide-y">{record.attendance.map((row, index) => <li key={index} className="flex flex-wrap gap-2 py-2 text-sm">
          <time dateTime={row.occurs_on}>{date(row.occurs_on)}</time>
          <StatusBadge status={row.status}>{t(`attendance_${row.status}`)}</StatusBadge>
          {row.justified && t("attendanceJustified")}
        </li>)}</ul>
        {!record.attendance.length && <p>{t("emptyAttendance")}</p>}
      </>}
    </details>
    <details>
      <summary className="cursor-pointer font-semibold">{t("recordConduct")}</summary>
      <ul className="divide-y">{record.conduct.map(row => <li key={row.id} className="grid gap-1 py-2 text-sm">
        <strong>{date(row.occurred_at)} · {t(`conduct.options.${row.category}.name`, { defaultValue: row.category })} · {row.reference_points} {t("recordPoints")}</strong>
        <span>{row.description}</span>{row.proposed_action && <span>{row.proposed_action}</span>}
      </li>)}</ul>
      {!record.conduct.length && <p>{t("recordEmpty")}</p>}
    </details>
  </section>
}
