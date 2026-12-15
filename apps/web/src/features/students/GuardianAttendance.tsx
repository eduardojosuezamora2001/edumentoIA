import { useId, useState } from "react"
import { useTranslation } from "react-i18next"
import type { z } from "zod"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { FilterHeading, FilterLayout, FilterPagination, FilterPanel, FilterResults } from "../../components/FilterLayout"
import { StatusBadge } from "../../components/StatusBadge"
import type { academicRecordSchema } from "./AcademicRecord"

type Attendance = z.infer<typeof academicRecordSchema>["attendance"]
const statuses = ["present", "late", "absent"] as const

export function GuardianAttendance({ entries }: { entries: Attendance }) {
  const { t, i18n } = useTranslation("students")
  const id = useId()
  const [day, setDay] = useState("")
  const [status, setStatus] = useState("")
  const [limit, setLimit] = useState(10)
  const [requestedPage, setPage] = useState(1)
  const groups = new Map<string, Attendance[number] & { total: number; justifiedCount: number }>()
  for (const entry of entries) {
    if ((day && day !== entry.occurs_on) || (status && status !== entry.status)) continue
    const key = `${entry.occurs_on}/${entry.status}`
    const row = groups.get(key) ?? { ...entry, total: 0, justifiedCount: 0 }
    row.total += 1
    row.justifiedCount += Number(entry.justified)
    groups.set(key, row)
  }
  const rows = [...groups.entries()].sort(([, a], [, b]) =>
    b.occurs_on.localeCompare(a.occurs_on) || statuses.indexOf(a.status) - statuses.indexOf(b.status))
  const pages = Math.max(1, Math.ceil(rows.length / limit))
  const page = Math.min(requestedPage, pages)
  const date = new Intl.DateTimeFormat(i18n.language, { dateStyle: "medium", timeZone: "UTC" })
  return <FilterLayout>
    <FilterHeading title={t("attendance")} headingAs="h2" headingVisuallyHidden />
    <FieldGroup className="flex-row flex-wrap gap-3">
      <Field className="w-full sm:w-44">
        <FieldLabel htmlFor={id + "-date"}>{t("historyDate")}</FieldLabel>
        <Input type="date" id={id + "-date"} value={day} onChange={event => { setDay(event.target.value); setPage(1) }} />
      </Field>
      <Field className="w-full sm:w-52">
        <FieldLabel htmlFor={id + "-status"}>{t("attendanceFilterStatus")}</FieldLabel>
        <NativeSelect id={id + "-status"} value={status} onChange={event => { setStatus(event.target.value); setPage(1) }}>
          <NativeSelectOption value="">{t("attendanceAllStatuses")}</NativeSelectOption>
          {statuses.map(value => <NativeSelectOption key={value} value={value}>{t(`attendance_${value}`)}</NativeSelectOption>)}
        </NativeSelect>
      </Field>
    </FieldGroup>
    <FilterPanel>
      <FilterResults filterKey={`${day}/${status}`} limit={limit} page={page} loading={false}>
        {rows.length ? <table className="w-full text-left text-sm">
          <caption className="sr-only">{t("attendance")}</caption>
          <thead className="sticky top-0 bg-muted">
            <tr>{["historyDate", "attendanceFilterStatus", "attendanceRecordCount", "attendanceJustifiedCount"].map(key =>
              <th key={key} scope="col" className="whitespace-nowrap border-b px-4 py-3">{t(key)}</th>)}</tr>
          </thead>
          <tbody>{rows.slice((page - 1) * limit, page * limit).map(([key, row]) => (
            <tr key={key} className="border-b last:border-b-0 odd:bg-muted/25">
              <th scope="row" className="whitespace-nowrap px-4 py-3 font-medium">
                <time dateTime={row.occurs_on}>{date.format(new Date(row.occurs_on))}</time>
              </th>
              <td className="px-4 py-3"><StatusBadge status={row.status}>{t(`attendance_${row.status}`)}</StatusBadge></td>
              <td className="px-4 py-3 tabular-nums">{row.total}</td>
              <td className="px-4 py-3 tabular-nums">{row.justifiedCount}</td>
            </tr>
          ))}</tbody>
        </table> : <p className="p-4">{t(day || status ? "attendanceNoMatches" : "emptyAttendance")}</p>}
      </FilterResults>
      <FilterPagination limit={limit} page={page} totalPages={pages} loading={false}
        hasPrevious={page > 1} hasNext={page < pages} onLimitChange={value => { setLimit(value); setPage(1) }}
        previous={() => setPage(page - 1)} next={() => setPage(page + 1)} />
    </FilterPanel>
  </FilterLayout>
}
