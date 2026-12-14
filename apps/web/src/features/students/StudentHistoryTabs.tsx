import { useId, useState, type ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { useQuery } from "@tanstack/react-query"
import { api } from "../../services/http"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { FilterHeading, FilterLayout, FilterPagination, FilterPanel, FilterResults } from "../../components/FilterLayout"
import { StatusBadge } from "../../components/StatusBadge"
import type { academicRecordSchema } from "./AcademicRecord"
import { AcademicSummary } from "./AcademicSummary"

type RecordData = z.infer<typeof academicRecordSchema>
type HistoryRow = { id: string; year: string; date?: string; content: ReactNode }
type AttendanceStatus = RecordData["attendance"][number]["status"]
const attendanceStatuses: AttendanceStatus[] = ["present", "late", "absent"]

function YearFilter({ years, year, change, allowAll = true }: {
  years: string[]; year: string; change: (year: string) => void; allowAll?: boolean
}) {
  const { t } = useTranslation("students")
  const id = useId()
  return <Field className="w-auto">
    <FieldLabel htmlFor={id}>{t("academicSummary.academicYear")}</FieldLabel>
    <NativeSelect id={id} value={year} onChange={event => change(event.target.value)}>
      {allowAll && <NativeSelectOption value="">{t("academicSummary.allYears")}</NativeSelectOption>}
      {years.map(value => <NativeSelectOption key={value} value={value}>{value}</NativeSelectOption>)}
    </NativeSelect>
  </Field>
}

function HistoryList({ title, rows, dateFilter = false, cards = false, columns }: {
  title: string; rows: HistoryRow[]; dateFilter?: boolean; cards?: boolean; columns?: string[]
}) {
  const { t } = useTranslation("students")
  const [year, setYear] = useState("")
  const [day, setDay] = useState("")
  const [limit, setLimit] = useState(10)
  const [requestedPage, setPage] = useState(1)
  const dateId = useId()
  const visible = rows.filter(row => (!year || row.year === year) && (!day || row.date === day))
  const pages = Math.max(1, Math.ceil(visible.length / limit))
  const page = Math.min(requestedPage, pages)
  const pageRows = visible.slice((page - 1) * limit, page * limit)
  return <FilterLayout presentation={cards ? "cards" : "list"}>
    <FilterHeading title={title} headingAs="h2" headingVisuallyHidden />
    <FieldGroup className="flex-row flex-wrap items-end gap-3">
      <YearFilter years={[...new Set(rows.map(row => row.year))].sort().reverse()} year={year}
        change={value => { setYear(value); setPage(1) }} />
      {dateFilter && <Field className="w-auto">
        <FieldLabel htmlFor={dateId}>{t("historyDate")}</FieldLabel>
        <Input id={dateId} type="date" value={day} onChange={event => { setDay(event.target.value); setPage(1) }} />
      </Field>}
    </FieldGroup>
    <FilterPanel>
      <FilterResults filterKey={`${year}/${day}`} limit={limit} page={page} loading={false}>
        {!visible.length ? <p className="p-4">{t("recordEmpty")}</p> : columns ? (
          <table className="w-full border-separate border-spacing-0 text-sm">
            <caption className="sr-only">{title}</caption>
            <thead className="sticky top-0 bg-muted text-left">
              <tr>{columns.map(column => <th key={column} scope="col" className="whitespace-nowrap border-b px-4 py-3">{column}</th>)}</tr>
            </thead>
            <tbody>{pageRows.map(row => <tr key={row.id} className="odd:bg-muted/25 hover:bg-muted/50 [&>*]:border-b [&>*]:px-4 [&>*]:py-3">
              {row.content}
            </tr>)}</tbody>
          </table>
        ) : <ul className={cards ? "grid gap-3 md:grid-cols-2 xl:grid-cols-3" : "divide-y"}>
          {pageRows.map(row => <li
            className={cards ? "grid gap-2 rounded-xl border bg-card p-4" : "flex flex-wrap items-center gap-x-3 gap-y-1 p-3 text-sm"}
            key={row.id}>{row.content}</li>)}
        </ul>}
      </FilterResults>
      <FilterPagination limit={limit} page={page} totalPages={pages} loading={false}
        hasPrevious={page > 1} hasNext={page < pages} onLimitChange={value => { setLimit(value); setPage(1) }}
        previous={() => setPage(page - 1)} next={() => setPage(page + 1)} />
    </FilterPanel>
  </FilterLayout>
}

type GradeScope = { base: string; token: string }

function FinalGrade({ scope, enrollmentId }: { scope: GradeScope; enrollmentId: string }) {
  const { t, i18n } = useTranslation("students")
  const path = `${scope.base}/my/enrollments/${enrollmentId}/final-grade`
  const result = useQuery({
    queryKey: ["own-final-grade", path, scope.token],
    queryFn: ({ signal }) => api(path, scope.token, z.object({
      result_percent: z.union([z.string(), z.number()]).nullable(), closed: z.boolean(),
    }), { signal }),
  })
  if (result.isPending) return t("loading")
  if (result.isError) return t("historyFinalUnavailable")
  if (!result.data.closed || result.data.result_percent === null) return t("historyFinalPending")
  return new Intl.NumberFormat(i18n.language, { style: "percent", maximumFractionDigits: 2 })
    .format(Number(result.data.result_percent) / 100)
}

function GradeTable({ records, scope }: { records: RecordData[]; scope?: GradeScope }) {
  const { t, i18n } = useTranslation("students")
  const currentYear = new Intl.DateTimeFormat("en", { year: "numeric", timeZone: "America/Costa_Rica" })
    .format(new Date())
  const [selectedYear, setYear] = useState<string>()
  const year = selectedYear ?? currentYear
  const [classroom, setClassroom] = useState("")
  const classroomId = useId()
  const scores = new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 2 })
  const percent = new Intl.NumberFormat(i18n.language, { style: "percent", maximumFractionDigits: 1 })
  const columns = ["historyEvaluation", "historyType", "historySubject", "academicSummary.academicYear", "gradeEarned", "historyPercentage"]
  const rows = records.flatMap(record => {
    const groups = new Map(record.enrollments.map(row => [row.group_id, row]))
    const published = new Map<string, RecordData["assessment_grades"][number] | RecordData["grades"][number]>(
      record.assessment_grades.map(row => [row.activity_id, row]),
    )
    for (const row of [...record.grades].reverse()) published.set(row.activity_id, row)
    return [...published.values()].map(row => ({
      ...row, year: groups.get(row.group_id)?.year?.toString() ?? "",
      subject: groups.get(row.group_id)?.subject_name ?? groups.get(row.group_id)?.group ?? "",
      enrollmentId: groups.get(row.group_id)?.enrollment_id,
      period: groups.get(row.group_id)?.period,
      section: groups.get(row.group_id)?.group,
      institution: record.institution_name,
    }))
  }).sort((a, b) => b.year.localeCompare(a.year) || a.subject.localeCompare(b.subject))
  const years = [...new Set([currentYear, ...rows.map(row => row.year).filter(Boolean)])].sort().reverse()
  const inYear = rows.filter(row => row.year === year)
  const options = [...new Map(inYear.map(row => [row.group_id, row])).values()]
  const selected = options.find(row => row.group_id === classroom) ?? options[0]
  const visible = inYear.filter(row => row.group_id === selected?.group_id)
  return <div className="grid gap-3">
    <FieldGroup className="flex-row flex-wrap items-end gap-3">
      <YearFilter years={years} year={year} allowAll={false} change={value => { setYear(value); setClassroom("") }} />
      {selected && <Field className="w-auto max-w-full">
        <FieldLabel htmlFor={classroomId}>{t("historySubject")}</FieldLabel>
        <NativeSelect id={classroomId} value={selected.group_id} onChange={event => setClassroom(event.target.value)}>
          {options.map(row => <NativeSelectOption key={row.group_id} value={row.group_id}>
            {[row.subject, row.section === row.subject ? "" : row.section, row.period ?? row.year,
              records.length > 1 ? row.institution : ""].filter(Boolean).join(" · ")}
          </NativeSelectOption>)}
        </NativeSelect>
      </Field>}
    </FieldGroup>
    {!visible.length ? <p>{t("emptyGrades")}</p> : <div role="region" aria-label={t("grades")} tabIndex={0}
      className="max-h-[65svh] overflow-auto rounded-lg border bg-card">
      <table className="w-full border-separate border-spacing-0 text-sm">
        <caption className="sr-only">{t("grades")}</caption>
        <thead className="sticky top-0 bg-muted text-left">
          <tr>{columns.map(label => <th scope="col" key={label} className="whitespace-nowrap border-e border-b px-3 py-2 last:border-e-0">{t(label)}</th>)}</tr>
        </thead>
        <tbody>
          {visible.map(row => <tr key={row.activity_id} className="odd:bg-muted/30 hover:bg-muted/60">
            <th scope="row" className="min-w-56 border-e border-b px-3 py-2 text-left font-medium">
              {row.activity_title}
              {records.length > 1 && <span className="block text-xs text-muted-foreground">{row.institution}</span>}
            </th>
            <td className="border-e border-b px-3 py-2">{row.kind ? t(`classroom:${row.kind}`, { defaultValue: row.kind }) : "—"}</td>
            <td className="border-e border-b px-3 py-2">{row.subject || "—"}</td>
            <td className="border-e border-b px-3 py-2">{row.year || "—"}</td>
            <td className="whitespace-nowrap border-e border-b px-3 py-2 text-right tabular-nums">{scores.format(Number(row.points))} / {scores.format(Number(row.max_points))}</td>
            <td className="border-b px-3 py-2 text-right tabular-nums">{Number(row.max_points) > 0 ? percent.format(Number(row.points) / Number(row.max_points)) : "—"}</td>
          </tr>)}
        </tbody>
        <tfoot className="sticky bottom-0 bg-muted font-semibold">
          <tr><th scope="row" colSpan={5} className="border-t px-3 py-3 text-left">{t("historyFinalGrade")}</th>
            <td className="whitespace-nowrap border-t px-3 py-3 text-right tabular-nums" aria-live="polite">
              {scope && selected?.enrollmentId
                ? <FinalGrade scope={scope} enrollmentId={selected.enrollmentId} />
                : t("historyFinalUnavailable")}
            </td>
          </tr>
        </tfoot>
      </table>
    </div>}
  </div>
}

export function StudentHistoryTabs({ records, scope }: { records: RecordData[]; scope?: GradeScope }) {
  const { t, i18n } = useTranslation("students")
  const formatter = new Intl.DateTimeFormat(i18n.language, { dateStyle: "medium", timeZone: "America/Costa_Rica" })
  const dayKey = new Intl.DateTimeFormat("sv-SE", { year: "numeric", month: "2-digit", day: "2-digit", timeZone: "America/Costa_Rica" })
  const displayDate = (value: string) => formatter.format(new Date(value.length === 10 ? value + "T12:00:00Z" : value))
  const history = records.flatMap(record => {
    const sections = record.section_history ?? []
    const sectionYears = new Set(sections.map(row => row.year))
    const direct = new Map<string, RecordData["enrollments"][number]>()
    for (const row of record.enrollments) {
      if (sectionYears.has(row.year)) continue
      const key = JSON.stringify([row.year, row.period, row.group])
      const existing = direct.get(key)
      if (!existing || row.started_at < existing.started_at) direct.set(key, row)
    }
    return [
      ...sections.map(row => ({ ...row, classroomKey: row.section_id })),
      ...Array.from(direct, ([key, row]) => ({ ...row, id: key, code: row.group, classroomKey: key })),
    ].map(row => ({ ...row, institution: record.institution_name, recordId: record.record_id }))
  }).sort((a, b) => b.year - a.year || b.started_at.localeCompare(a.started_at))
  const classrooms = new Map<string, HistoryRow>()
  const enrollments = history.map(row => {
    const classroomId = `${row.recordId}/${row.classroomKey}`
    if (!classrooms.has(classroomId)) classrooms.set(classroomId, {
      id: classroomId, year: String(row.year),
      content: <><span className="text-sm font-medium text-muted-foreground">{row.period}</span>
        <strong className="text-2xl">{row.code}</strong>
        <span className="text-sm text-muted-foreground">{row.institution}</span></>,
    })
    return {
      id: `${row.recordId}/${row.id}`, year: String(row.year),
      content: <><div className="flex flex-wrap items-center justify-between gap-2">
        <strong className="text-lg">{row.period}</strong>
        <StatusBadge status={row.ended_at ? "closed" : "active"}>
          {t(row.ended_at ? "historyEnrollmentEnded" : "status_active")}
        </StatusBadge>
      </div><span className="text-sm">{row.code} · {row.institution}</span>
      <span className="text-sm text-muted-foreground">{displayDate(row.started_at)}{row.ended_at && ` – ${displayDate(row.ended_at)}`}</span></>,
    }
  })
  const attendanceDays = new Map<string, {
    date: string; institution: string
    counts: Record<AttendanceStatus, { total: number; justified: number }>
  }>()
  for (const record of records) {
    for (const row of record.attendance) {
      const key = `${record.institution_id}/${row.occurs_on}`
      const day = attendanceDays.get(key) ?? {
        date: row.occurs_on, institution: record.institution_name,
        counts: { present: { total: 0, justified: 0 }, late: { total: 0, justified: 0 }, absent: { total: 0, justified: 0 } },
      }
      day.counts[row.status].total++
      if (row.justified) day.counts[row.status].justified++
      attendanceDays.set(key, day)
    }
  }
  const attendance = [...attendanceDays].sort(([, a], [, b]) => b.date.localeCompare(a.date)).map(([id, day]) => ({
    id, year: day.date.slice(0, 4), date: day.date,
    content: <>
      <th scope="row" className="whitespace-nowrap text-left font-semibold"><time dateTime={day.date}>{displayDate(day.date)}</time></th>
      <td className="min-w-48">{day.institution}</td>
      {attendanceStatuses.map(status => <td key={status} className="tabular-nums">
        {day.counts[status].total > 0 ? <StatusBadge status={status}>{day.counts[status].total}</StatusBadge> : "—"}
      </td>)}
      <td className="whitespace-nowrap text-muted-foreground">
        {attendanceStatuses.filter(status => day.counts[status].justified > 0)
          .map(status => `${t(`attendance_${status}`)} · ${day.counts[status].justified}`).join(", ") || "—"}
      </td>
    </>,
  }))
  const conduct = records.flatMap(record => record.conduct.map(row => {
    const date = dayKey.format(new Date(row.occurred_at))
    return {
      id: row.id, year: date.slice(0, 4), date,
      content: <><time dateTime={row.occurred_at}>{displayDate(row.occurred_at)}</time><span>{record.institution_name}</span>
        <strong>{t(`conduct.options.${row.category}.name`, { defaultValue: row.category })} · {row.reference_points} {t("recordPoints")}</strong>
        <p className="basis-full">{row.description}</p>{row.proposed_action && <p className="basis-full">{row.proposed_action}</p>}</>,
    }
  }))
  return <Tabs defaultValue="classes" className="gap-4">
    <TabsList variant="line" className="max-w-full overflow-x-auto" aria-label={t("myAcademicRecord")}>
      <TabsTrigger value="classes">{t("historyClassrooms")}</TabsTrigger>
      <TabsTrigger value="enrollments">{t("historyEnrollments")}</TabsTrigger>
      <TabsTrigger value="grades">{t("grades")}</TabsTrigger>
      <TabsTrigger value="attendance">{t("attendance")}</TabsTrigger>
      <TabsTrigger value="conduct">{t("recordConduct")}</TabsTrigger>
      {scope && <TabsTrigger value="summary">{t("academicSummary.tab")}</TabsTrigger>}
    </TabsList>
    <TabsContent value="classes"><HistoryList title={t("historyClassrooms")} rows={[...classrooms.values()]} cards /></TabsContent>
    <TabsContent value="enrollments"><HistoryList title={t("historyEnrollments")} rows={enrollments} cards /></TabsContent>
    <TabsContent value="grades"><GradeTable records={records} scope={scope} /></TabsContent>
    <TabsContent value="attendance"><HistoryList title={t("attendance")} rows={attendance} dateFilter
      columns={[t("historyDate"), t("common:institution"), ...attendanceStatuses.map(status => t(`attendance_${status}`)), t("attendanceJustified")]} /></TabsContent>
    <TabsContent value="conduct"><HistoryList title={t("recordConduct")} rows={conduct} dateFilter /></TabsContent>
    {scope && <TabsContent value="summary"><AcademicSummary base={scope.base} token={scope.token} /></TabsContent>}
  </Tabs>
}
