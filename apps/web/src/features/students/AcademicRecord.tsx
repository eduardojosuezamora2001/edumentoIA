import type { PropsWithChildren } from "react"
import { useTranslation } from "react-i18next"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { z } from "zod"
import { StatusBadge } from "../../components/StatusBadge"
import { ApiError } from "../../services/http"
import { ClassroomDirectory } from "../classroom/ClassroomDirectory"
import { GuardianGrades } from "./GuardianGrades"
import { GuardianAttendance } from "./GuardianAttendance"
import { GuardianConductReports } from "./GuardianConductReports"
import { ConductScore } from "./ConductScore"

const enrollment = z.object({
  enrollment_id: z.guid().nullish(),
  group_id: z.guid(), group: z.string(), period: z.string(), year: z.number(), status: z.string(),
  started_at: z.string(), ended_at: z.string().nullable(),
  subject_name: z.string().nullish(),
  teacher_names: z.array(z.string()).default([]),
})
export const academicRecordSchema = z.object({
  record_id: z.guid(),
  institution_id: z.guid(),
  institution_name: z.string(),
  student_name: z.string(),
  current_sections: z.array(z.string()).default([]),
  section_history: z.array(z.object({
    id: z.guid(), section_id: z.guid(), code: z.string(), period: z.string(), year: z.number(),
    started_at: z.string(), ended_at: z.string().nullable(),
  })).optional(),
  enrollments: z.array(enrollment),
  attendance: z.array(z.object({ occurs_on: z.string(), status: z.enum(["present", "absent", "late"]), justified: z.boolean() })),
  grades: z.array(z.object({
    group_id: z.guid(), activity_id: z.guid(), activity_title: z.string(),
    kind: z.string().default(""),
    feedback: z.string().nullish(),
    points: z.coerce.string(), max_points: z.coerce.string(), recorded_at: z.string(),
  })),
  assessment_grades: z.array(z.object({
    activity_id: z.guid(), activity_title: z.string(), group_id: z.guid(),
    kind: z.string().default(""),
    attempt_number: z.number(), points: z.coerce.string(), max_points: z.coerce.string(),
  })).default([]),
  conduct: z.array(z.object({
    id: z.guid(), occurred_at: z.string(), category: z.string(), description: z.string(),
    proposed_action: z.string().nullable(), reference_points: z.number(),
    issuer_name: z.string().nullish(), subject_name: z.string().nullish(),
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

function RecordSection({ tabbed, label, value, open, children }: PropsWithChildren<{
  tabbed: boolean; label: string; value: string; open?: boolean
}>) {
  if (tabbed) return <TabsContent value={value} className="pt-2">{children}</TabsContent>
  return <details open={open}>
    <summary className="cursor-pointer font-semibold">{label}</summary>
    {children}
  </details>
}

export function AcademicRecord({ record, activities = false, canViewAttendance = true, canViewGrades = true, family = false }: {
  record: z.infer<typeof academicRecordSchema>
  activities?: boolean
  canViewAttendance?: boolean
  canViewGrades?: boolean
  family?: boolean
}) {
  const { t, i18n } = useTranslation("students")
  const date = (value: string) => new Intl.DateTimeFormat(i18n.language, {
    dateStyle: "medium", timeZone: "America/Costa_Rica",
  }).format(new Date(value.length === 10 ? `${value}T12:00:00Z` : value))
  const groups = new Map(record.enrollments.map(row => [row.group_id, row.group]))
  const publishedActivities = new Set(record.grades.map(row => row.activity_id))
  const assessmentGrades = record.assessment_grades.filter(row => !publishedActivities.has(row.activity_id))
  const periods = new Map<string, typeof record.enrollments>()
  for (const row of record.enrollments) {
    const key = `${row.year} · ${row.period}`
    const rows = periods.get(key)
    if (rows) rows.push(row)
    else periods.set(key, [row])
  }
  const sections = <>
    <RecordSection tabbed={family} value="classes" label={t("recordClasses")} open>
      {family ? <div className="grid gap-5">
        <div className="grid gap-1 rounded-lg border bg-muted/40 px-4 py-3">
          <h3 className="font-semibold">{t("academic:section_id")}</h3>
          <p className="text-muted-foreground">{Array.from(new Set(record.current_sections)).join(" · ") || t("familyClassNoSection")}</p>
        </div>
        <ClassroomDirectory
          headingAs="h2"
          readOnly
          loading={false}
          error={false}
          emptyMessage={t("familyClassEmpty")}
          rooms={record.enrollments.filter(row => row.status === "active").map(row => ({
            id: row.group_id,
            code: row.group,
            subject_name: row.subject_name ?? undefined,
            teacherNames: row.teacher_names,
            institutionId: record.institution_id,
          }))}
        />
      </div> : <>
      {Array.from(periods, ([period, rows]) => <div key={period} className="mt-3">
        <h3 className="text-sm font-medium">{period}</h3>
        <ul className="divide-y">{rows.map(row => <li key={`${row.group_id}/${row.started_at}`} className="flex flex-wrap justify-between gap-2 py-2 text-sm">
          <span>{row.subject_name ? `${row.subject_name} · ` : ""}{row.group} · {date(row.started_at)}{row.ended_at && ` – ${date(row.ended_at)}`}</span>
          <StatusBadge status={row.status}>{t(`status_${row.status}`, { defaultValue: row.status })}</StatusBadge>
        </li>)}</ul>
      </div>)}
      {!record.enrollments.length && <p className="text-sm text-muted-foreground">{t("recordEmpty")}</p>}
      </>}
    </RecordSection>
    {activities && !family && <RecordSection tabbed={false} value="activities" label={t("recordActivities")} open>
      <ul className="divide-y">{record.activities.map(row => <li key={row.id} className="py-2 text-sm">
        {row.title} · {groups.get(row.group_id)} · {t(`classroom:${row.kind}`, { defaultValue: row.kind })}
        {row.due_at && ` · ${date(row.due_at)}`}
      </li>)}</ul>
      {!record.activities.length && <p className="text-sm text-muted-foreground">{t("recordEmpty")}</p>}
    </RecordSection>}
    <RecordSection tabbed={family} value="grades" label={t(family ? "guardianEvaluations" : "grades")}>
      {family ? <GuardianGrades key={record.record_id} record={record} canViewGrades={canViewGrades} />
        : !canViewGrades ? <p>{t("gradesNotGranted")}</p> : <>
        <ul className="divide-y">{record.grades.map(row => <li key={`${row.activity_id}/${row.recorded_at}`} className="py-2 text-sm">
          {row.activity_title} · {groups.get(row.group_id)} · {date(row.recorded_at)} · {row.points} / {row.max_points}
        </li>)}
        {assessmentGrades.map(row => <li key={row.activity_id} className="py-2 text-sm">
          {row.activity_title} · {groups.get(row.group_id)} · {row.points} / {row.max_points}
        </li>)}</ul>
        {!record.grades.length && !assessmentGrades.length && <p>{t("emptyGrades")}</p>}
      </>}
    </RecordSection>
    <RecordSection tabbed={family} value="attendance" label={t("attendance")}>
      {!canViewAttendance ? <p>{t("attendanceNotGranted")}</p>
        : family ? <GuardianAttendance entries={record.attendance} /> : <>
        <ul className="divide-y">{record.attendance.map((row, index) => <li key={index} className="flex flex-wrap gap-2 py-2 text-sm">
          <time dateTime={row.occurs_on}>{date(row.occurs_on)}</time>
          <StatusBadge status={row.status}>{t(`attendance_${row.status}`)}</StatusBadge>
          {row.justified && t("attendanceJustified")}
        </li>)}</ul>
        {!record.attendance.length && <p>{t("emptyAttendance")}</p>}
      </>}
    </RecordSection>
    <RecordSection tabbed={family} value="conduct" label={t("recordConduct")}>
      {family ? <GuardianConductReports reports={record.conduct} /> : <>
      <ul className="divide-y">{record.conduct.map(row => <li key={row.id} className="grid gap-1 py-2 text-sm">
        <strong>{date(row.occurred_at)} · {t(`conduct.options.${row.category}.name`, { defaultValue: row.category })} · {row.reference_points} {t("recordPoints")}</strong>
        <span>{row.description}</span>{row.proposed_action && <span>{row.proposed_action}</span>}
      </li>)}</ul>
      {!record.conduct.length && <p>{t("recordEmpty")}</p>}
      </>}
    </RecordSection>
  </>
  return <section className="grid min-w-0 gap-4 rounded-xl border bg-card p-4 sm:p-6">
    <header className="grid gap-1">
      <h2 className={family ? "wrap-break-word text-2xl font-semibold tracking-tight sm:text-3xl" : "text-lg font-semibold"}>{record.student_name}</h2>
      {family && <ConductScore enrollments={record.enrollments} reports={record.conduct} sections={record.current_sections} />}
      <p className="text-muted-foreground">{record.institution_name}</p>
    </header>
    {family ? <Tabs defaultValue="classes">
      <TabsList variant="line" aria-label={t("familyStudents")}>
        <TabsTrigger value="classes">{t("academic:classroomsTab")}</TabsTrigger>
        <TabsTrigger value="grades">{t("guardianEvaluations")}</TabsTrigger>
        <TabsTrigger value="attendance">{t("attendance")}</TabsTrigger>
        <TabsTrigger value="conduct">{t("recordConduct")}</TabsTrigger>
      </TabsList>
      {sections}
    </Tabs> : sections}
  </section>
}
