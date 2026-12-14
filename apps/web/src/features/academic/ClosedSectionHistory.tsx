import { useId, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Link } from "react-router-dom"
import { useTranslation } from "react-i18next"
import { buttonVariants } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { Field, FieldLabel } from "@workspace/ui/components/field"
import { FilterHeading, FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { Choice } from "./CatalogScopeFields"
import { allOptions } from "./classroom-setup-options"

async function loadHistory(institution: string, token: string) {
  const [groups, periods, offerings, sections, links, programSubjects, subjects] = await Promise.all(
    ["groups", "periods", "offerings", "sections", "section-groups", "program-subjects", "subjects"]
      .map(resource => allOptions(institution, resource, token)),
  )
  const byId = <T extends { id: string }>(rows: T[]) => new Map(rows.map(row => [row.id, row]))
  const periodById = byId(periods)
  const offeringById = byId(offerings)
  const sectionById = byId(sections)
  const programSubjectById = byId(programSubjects)
  const subjectById = byId(subjects)
  const sectionsByGroup = new Map<string, string[]>()
  for (const link of links) {
    if (!link.group_id || !link.section_id) continue
    const ids = sectionsByGroup.get(link.group_id) ?? []
    ids.push(link.section_id)
    sectionsByGroup.set(link.group_id, ids)
  }
  const history = new Map<string, {
    id: string; name: string; from: string; to: string
    classrooms: { id: string; name: string }[]
  }>()
  for (const group of groups) {
    if (group.status !== "closed") continue
    const offering = offeringById.get(group.offering_id ?? "")
    const period = periodById.get(offering?.period_id ?? "")
    if (!period?.starts_on || !period.ends_on) continue
    const subject = subjectById.get(programSubjectById.get(offering?.program_subject_id ?? "")?.subject_id ?? "")
    const sectionIds = sectionsByGroup.get(group.id) ?? [group.id]
    for (const id of sectionIds) {
      const section = sectionById.get(id)
      const row = history.get(id) ?? {
        id, name: section?.name ?? group.code ?? "",
        from: period.starts_on, to: period.ends_on, classrooms: [],
      }
      row.classrooms.push({ id: group.id, name: subject?.name ?? group.code ?? "" })
      history.set(id, row)
    }
  }
  return [...history.values()].sort((a, b) => b.from.localeCompare(a.from) || a.name.localeCompare(b.name))
}

export function ClosedSectionHistory({ institution, token }: { institution: string; token: string }) {
  const { t, i18n } = useTranslation("academic")
  const dateId = useId()
  const [year, setYear] = useState("")
  const [day, setDay] = useState("")
  const [limit, setLimit] = useState(10)
  const [requestedPage, setPage] = useState(1)
  const history = useQuery({
    queryKey: ["closed-section-history", institution, token],
    queryFn: () => loadHistory(institution, token),
  })
  const entries = history.data ?? []
  const years = [...new Set(entries.map(row => row.from.slice(0, 4)))]
  const rows = entries.filter(row => (!year || row.from.startsWith(year)) && (!day || (row.from <= day && day <= row.to)))
  const pages = Math.max(1, Math.ceil(rows.length / limit))
  const page = Math.min(requestedPage, pages)
  const dates = new Intl.DateTimeFormat(i18n.language, { dateStyle: "medium", timeZone: "UTC" })

  return <FilterLayout>
    <FilterHeading title={t("closedSectionsHistory")} headingAs="h2" />
    <div className="flex flex-wrap items-end gap-3">
      <Choice name="historyYear" label={t("schoolYearTab")} placeholder={t("historyAllYears")} optional value={year}
        options={years.map(value => ({ id: value, label: value }))}
        onChange={value => { setYear(value); setPage(1) }} />
      <Field className="w-auto">
        <FieldLabel htmlFor={dateId}>{t("historyPeriodDate")}</FieldLabel>
        <Input id={dateId} type="date" value={day}
          onChange={event => { setDay(event.currentTarget.value); setPage(1) }} />
      </Field>
    </div>
    <FilterPanel>
      <FilterResults filterKey={`${year}/${day}`} limit={limit} page={page} loading={history.isPending}>
        {history.isPending ? <p className="p-4" role="status">{t("loading")}</p>
          : history.isError ? <p className="p-4" role="alert">{t("requestError")}</p>
          : rows.length === 0 ? <p className="p-4">{t("noClosedClassrooms")}</p>
          : <ul className="divide-y">
            {rows.slice((page - 1) * limit, page * limit).map(row => (
              <li key={row.id} className="grid gap-2 p-4">
                <h3 className="font-semibold">{row.name}</h3>
                <p className="text-sm text-muted-foreground">{dates.formatRange(new Date(row.from), new Date(row.to))}</p>
                <div className="flex flex-wrap gap-2">
                  {row.classrooms.map(room => <Link key={room.id} className={buttonVariants({ variant: "outline", size: "sm" })}
                    to={`/institutions/${institution}/classrooms/${room.id}/grades`}
                    aria-label={t("historyViewSubjectGrades", { subject: room.name })}>{room.name}</Link>)}
                </div>
              </li>
            ))}
          </ul>}
      </FilterResults>
      <FilterPagination limit={limit} page={page} totalPages={pages} loading={history.isPending}
        hasPrevious={page > 1} hasNext={page < pages} previous={() => setPage(page - 1)}
        next={() => setPage(page + 1)} onLimitChange={value => { setLimit(value); setPage(1) }} />
    </FilterPanel>
  </FilterLayout>
}
