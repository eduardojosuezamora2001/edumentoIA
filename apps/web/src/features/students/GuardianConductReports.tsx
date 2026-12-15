import { useId, useState } from "react"
import { useTranslation } from "react-i18next"
import type { z } from "zod"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { FilterHeading, FilterLayout, FilterPagination, FilterPanel, FilterResults } from "../../components/FilterLayout"
import type { academicRecordSchema } from "./AcademicRecord"

type Reports = z.infer<typeof academicRecordSchema>["conduct"]
const categories = ["very_minor", "minor", "serious", "very_serious", "critical"]
const timeZone = "America/Costa_Rica"
const yearFormatter = new Intl.DateTimeFormat("en", { year: "numeric", timeZone })

export function GuardianConductReports({ reports }: { reports: Reports }) {
  const { t, i18n } = useTranslation("students")
  const id = useId()
  const [category, setCategory] = useState("")
  const [year, setYear] = useState("")
  const [limit, setLimit] = useState(10)
  const [requestedPage, setPage] = useState(1)
  const dateFormatter = new Intl.DateTimeFormat(i18n.language, { dateStyle: "medium", timeZone })
  const categoryLabel = (value: string) => t(`conduct.options.${value}.name`, { defaultValue: value })
  const rows = reports.map(report => ({ report, date: new Date(report.occurred_at) }))
    .filter(({ report, date }) => (!category || report.category === category) &&
      (!year || yearFormatter.format(date).startsWith(year)))
    .sort((a, b) => b.date.getTime() - a.date.getTime())
  const pages = Math.max(1, Math.ceil(rows.length / limit))
  const page = Math.min(requestedPage, pages)
  return <FilterLayout>
    <FilterHeading title={t("recordConduct")} headingAs="h2" headingVisuallyHidden />
    <FieldGroup className="flex-row flex-wrap gap-3">
      <Field className="w-full sm:w-52">
        <FieldLabel htmlFor={id + "-category"}>{t("conduct.category")}</FieldLabel>
        <NativeSelect id={id + "-category"} value={category} onChange={event => { setCategory(event.target.value); setPage(1) }}>
          <NativeSelectOption value="">{t("conduct.allCategories")}</NativeSelectOption>
          {categories.map(value => <NativeSelectOption key={value} value={value}>{categoryLabel(value)}</NativeSelectOption>)}
        </NativeSelect>
      </Field>
      <Field className="w-full sm:w-36">
        <FieldLabel htmlFor={id + "-year"}>{t("academicSummary.academicYear")}</FieldLabel>
        <Input id={id + "-year"} inputMode="numeric" maxLength={4} value={year}
          placeholder={t("academicSummary.allYears")}
          onChange={event => { setYear(event.target.value.replace(/\D/g, "")); setPage(1) }} />
      </Field>
    </FieldGroup>
    <FilterPanel>
      <FilterResults filterKey={`${category}/${year}`} limit={limit} page={page} loading={false}>
        {rows.length ? <ul className="divide-y">
          {rows.slice((page - 1) * limit, page * limit).map(({ report, date }) => (
            <li key={report.id} className="grid gap-2 p-4">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <strong>{categoryLabel(report.category)}</strong>
                <time dateTime={report.occurred_at} className="text-sm text-muted-foreground">{dateFormatter.format(date)}</time>
                <span className="rounded-full bg-muted px-2.5 py-1 text-xs">{report.reference_points} {t("recordPoints")}</span>
              </div>
              <p className="whitespace-pre-wrap wrap-anywhere text-sm">{report.description}</p>
              {report.proposed_action && <p className="whitespace-pre-wrap wrap-anywhere text-sm text-muted-foreground">{report.proposed_action}</p>}
            </li>
          ))}
        </ul> : <p className="p-4">{t(category || year ? "conduct.noMatches" : "conduct.empty")}</p>}
      </FilterResults>
      <FilterPagination limit={limit} page={page} totalPages={pages} loading={false}
        hasPrevious={page > 1} hasNext={page < pages} onLimitChange={value => { setLimit(value); setPage(1) }}
        previous={() => setPage(page - 1)} next={() => setPage(page + 1)} />
    </FilterPanel>
  </FilterLayout>
}
