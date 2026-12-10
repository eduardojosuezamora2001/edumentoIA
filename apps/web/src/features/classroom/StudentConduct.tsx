import { useId, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Field, FieldLabel } from "@workspace/ui/components/field"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { z } from "zod"
import { FilterLayout, FilterPagination, FilterPanel, FilterResults } from "../../components/FilterLayout"
import { api } from "../../services/http"

const categories = z.enum(["very_minor", "minor", "serious", "very_serious", "critical"])
const conductSchema = z.object({
  year: z.number(),
  score: z.number(),
  reports: z.array(z.object({
    id: z.guid(), category: categories, occurred_at: z.string(), reference_points: z.number(),
    description: z.string(), proposed_action: z.string().nullable(),
  })),
})

export function StudentConduct({ endpoint, token }: { endpoint: string; token: string }) {
  const { t, i18n } = useTranslation("classroom")
  const filterId = useId()
  const [category, setCategory] = useState("")
  const [requestedPage, setPage] = useState(1)
  const [limit, setLimit] = useState(10)
  const conduct = useQuery({
    queryKey: ["student-conduct", endpoint, token],
    queryFn: ({ signal }) => api(endpoint, token, conductSchema, { signal }),
  })
  if (conduct.isPending) return <p role="status">{t("loading")}</p>
  if (conduct.isError) return <p role="alert">{t("requestError")}</p>

  const { score, year, reports } = conduct.data
  const visible = reports.filter(report => !category || report.category === category)
  const totalPages = Math.max(1, Math.ceil(visible.length / limit))
  const page = Math.min(requestedPage, totalPages)
  const date = new Intl.DateTimeFormat(i18n.language, { dateStyle: "medium", timeZone: "America/Costa_Rica" })

  return <div className="grid gap-4">
    <header className="flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-card p-5">
      <div>
        <h2 className="text-lg font-semibold">{t("studentConductScore")}</h2>
        <p className="text-sm text-muted-foreground">{t("studentConductYear", { year })}</p>
      </div>
      <p className="text-2xl font-semibold tabular-nums">{score} / 100</p>
    </header>
    <FilterLayout>
      <Field className="max-w-xs">
        <FieldLabel htmlFor={filterId}>{t("students:conduct.category")}</FieldLabel>
        <NativeSelect id={filterId} value={category} onChange={event => { setCategory(event.target.value); setPage(1) }}>
          <NativeSelectOption value="">{t("studentAllConductCategories")}</NativeSelectOption>
          {categories.options.map(value => <NativeSelectOption key={value} value={value}>
            {t(`students:conduct.options.${value}.name`)}
          </NativeSelectOption>)}
        </NativeSelect>
      </Field>
      <FilterPanel>
        <FilterResults filterKey={category} limit={limit} page={page} loading={conduct.isFetching}>
          {visible.length ? <ul className="divide-y">
            {visible.slice((page - 1) * limit, page * limit).map(report => <li key={report.id} className="grid gap-2 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-semibold">{t(`students:conduct.options.${report.category}.name`)}</h3>
                <span className="text-sm text-muted-foreground tabular-nums">−{report.reference_points}</span>
              </div>
              <time className="text-sm text-muted-foreground" dateTime={report.occurred_at}>{date.format(new Date(report.occurred_at))}</time>
              <p className="whitespace-pre-wrap wrap-anywhere">{report.description}</p>
              {report.proposed_action ? <p className="text-sm text-muted-foreground wrap-anywhere">{report.proposed_action}</p> : null}
            </li>)}
          </ul> : <p className="p-4 text-muted-foreground">{t(category ? "studentNoMatchingConduct" : "studentNoConduct")}</p>}
        </FilterResults>
        <FilterPagination limit={limit} page={page} totalPages={totalPages} loading={conduct.isFetching}
          hasPrevious={page > 1} hasNext={page < totalPages}
          onLimitChange={value => { setLimit(value); setPage(1) }}
          previous={() => setPage(page - 1)} next={() => setPage(page + 1)} />
      </FilterPanel>
    </FilterLayout>
  </div>
}
