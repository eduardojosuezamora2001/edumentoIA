import { useId, useState } from "react"
import { useTranslation } from "react-i18next"
import type { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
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
        {rows.length ? <table className="w-full text-left text-sm">
          <caption className="sr-only">{t("recordConduct")}</caption>
          <thead className="sticky top-0 bg-muted">
            <tr>{["conduct.category", "historyDate", "conduct.referencePoints", "conduct.actions"].map(key =>
              <th key={key} scope="col" className="whitespace-nowrap border-b px-4 py-3">{t(key)}</th>)}</tr>
          </thead>
          <tbody>
          {rows.slice((page - 1) * limit, page * limit).map(({ report, date }) => (
            <tr key={report.id} className="border-b last:border-b-0 odd:bg-muted/25">
              <th scope="row" className="whitespace-nowrap px-4 py-3 font-medium">{categoryLabel(report.category)}</th>
              <td className="whitespace-nowrap px-4 py-3"><time dateTime={report.occurred_at}>{dateFormatter.format(date)}</time></td>
              <td className="px-4 py-3 tabular-nums">{report.reference_points}</td>
              <td className="px-4 py-3">
                <Dialog>
                  <DialogTrigger render={<Button variant="outline" size="sm" />}>{t("conduct.view")}</DialogTrigger>
                  <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-xl">
                    <DialogHeader>
                      <DialogTitle>{t("conduct.details")}</DialogTitle>
                      <DialogDescription>
                        {categoryLabel(report.category)} · {dateFormatter.format(date)} · {report.reference_points} {t("recordPoints")}
                      </DialogDescription>
                    </DialogHeader>
                    <dl className="grid gap-3 rounded-lg border bg-muted/30 p-3 sm:grid-cols-2">
                      <div>
                        <dt className="text-xs text-muted-foreground">{t("conduct.issuer")}</dt>
                        <dd>{report.issuer_name ?? t("conduct.notRecorded")}</dd>
                      </div>
                      <div>
                        <dt className="text-xs text-muted-foreground">{t("historySubject")}</dt>
                        <dd>{report.subject_name ?? t("conduct.notRecorded")}</dd>
                      </div>
                    </dl>
                    <section className="grid gap-1">
                      <h3 className="font-semibold">{t("conduct.description")}</h3>
                      <p className="whitespace-pre-wrap wrap-anywhere">{report.description}</p>
                    </section>
                    {report.proposed_action && <section className="grid gap-1">
                      <h3 className="font-semibold">{t("conduct.proposedAction")}</h3>
                      <p className="whitespace-pre-wrap wrap-anywhere">{report.proposed_action}</p>
                    </section>}
                  </DialogContent>
                </Dialog>
              </td>
            </tr>
          ))}
          </tbody>
        </table> : <p className="p-4">{t(category || year ? "conduct.noMatches" : "conduct.empty")}</p>}
      </FilterResults>
      <FilterPagination limit={limit} page={page} totalPages={pages} loading={false}
        hasPrevious={page > 1} hasNext={page < pages} onLimitChange={value => { setLimit(value); setPage(1) }}
        previous={() => setPage(page - 1)} next={() => setPage(page + 1)} />
    </FilterPanel>
  </FilterLayout>
}
