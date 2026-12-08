import { useId, useState, type FormEvent } from "react"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Link } from "react-router-dom"
import { StatusBadge } from "../../components/StatusBadge"
import { Button } from "@workspace/ui/components/button"
import { Empty, EmptyHeader, EmptyTitle } from "@workspace/ui/components/empty"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { FilterHeading, FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { useCursorPage } from "../../components/use-cursor-page"
import { useAuth } from "../auth/provider"
import { contextOptions, directoryKey, fetchInstitutions, type TerritoryManagement, type TerritoryUnit } from "./directory"
import { TerritorialCenterActions } from "./TerritorialManagement"
import { useDirectoryUrlFilters } from "./directory-filters"

type DraftField = "search" | "organization_id" | "institution_type" | "status"

type RegionalFilters = { organizationId: string; regionId: string; circuits: TerritoryUnit[]; management?: TerritoryManagement }

function DirectoryFilters({ userId, apply, regional, initialFilters, setCircuit, reset }: {
  userId: string
  apply: (form: FormData) => void
  regional?: RegionalFilters
  initialFilters: string
  setCircuit: (circuitId: string) => void
  reset: () => void
}) {
  const { t } = useTranslation()
  const id = useId()
  const { data } = useQuery({ ...contextOptions(userId), enabled: !regional })
  const initial = new URLSearchParams(initialFilters)
  const circuitId = initial.get("circuit_id") ?? ""
  initial.delete("circuit_id")
  const source = initial.toString()
  const [fields, setFields] = useState(() => ({ source, draft: initial }))
  const draft = fields.source === source ? fields.draft : initial
  if (fields.source !== source) setFields({ source, draft: initial })

  function change(name: DraftField, value: string) {
    setFields(previous => {
      const next = new URLSearchParams(previous.draft)
      next.set(name, value)
      return { source, draft: next }
    })
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    apply(new FormData(event.currentTarget))
  }

  return (
    <form onSubmit={submit} onReset={event => { event.preventDefault(); setFields({ source, draft: new URLSearchParams() }); reset() }} className="rounded-lg border bg-muted/25 p-4">
      <FieldGroup className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Field>
          <FieldLabel htmlFor={`${id}-search`}>{t("directorySearch")}</FieldLabel>
          <Input id={`${id}-search`} name="search" type="search" maxLength={100} value={draft.get("search") ?? ""} onChange={event => change("search", event.target.value)} />
        </Field>
        {regional ? (
          <Field>
            <FieldLabel htmlFor={`${id}-circuit`}>{t("territoryCircuit")}</FieldLabel>
            <NativeSelect id={`${id}-circuit`} name="circuit_id" className="w-full" value={circuitId} onChange={event => setCircuit(event.target.value)}>
              <NativeSelectOption value="">{t("territoryAllCircuits")}</NativeSelectOption>
              {circuitId && !regional.circuits.some(circuit => circuit.id === circuitId) && (
                <NativeSelectOption value={circuitId}>{t("territoryUnavailableCircuit")}</NativeSelectOption>
              )}
              {regional.circuits.map(circuit => <NativeSelectOption key={circuit.id} value={circuit.id}>{circuit.code} · {circuit.name}</NativeSelectOption>)}
            </NativeSelect>
          </Field>
        ) : data?.organizations.length ? (
          <Field>
            <FieldLabel htmlFor={`${id}-org`}>{t("organization")}</FieldLabel>
            <NativeSelect id={`${id}-org`} name="organization_id" className="w-full" value={draft.get("organization_id") ?? ""} onChange={event => change("organization_id", event.target.value)}>
              <NativeSelectOption value="">{t("allOrganizations")}</NativeSelectOption>
              {data.organizations.map(org => <NativeSelectOption key={org.id} value={org.id}>{org.name}</NativeSelectOption>)}
            </NativeSelect>
          </Field>
        ) : null}
        <Field>
          <FieldLabel htmlFor={`${id}-type`}>{t("institutionType")}</FieldLabel>
          <Input id={`${id}-type`} name="institution_type" maxLength={80} value={draft.get("institution_type") ?? ""} onChange={event => change("institution_type", event.target.value)} />
        </Field>
        <Field>
          <FieldLabel htmlFor={`${id}-status`}>{t("directoryStatus")}</FieldLabel>
          <NativeSelect id={`${id}-status`} name="status" className="w-full" value={draft.get("status") ?? ""} onChange={event => change("status", event.target.value)}>
            <NativeSelectOption value="">{t("allStatuses")}</NativeSelectOption>
            <NativeSelectOption value="active">{t("institutionActive")}</NativeSelectOption>
            <NativeSelectOption value="pending_setup">{t("institutionPending")}</NativeSelectOption>
            <NativeSelectOption value="suspended">{t("status_suspended")}</NativeSelectOption>
            <NativeSelectOption value="archived">{t("status_archived")}</NativeSelectOption>
          </NativeSelect>
        </Field>
      </FieldGroup>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button type="submit" size="sm">{t("applyFilters")}</Button>
        <Button type="reset" size="sm" variant="outline">{t("clearFilters")}</Button>
      </div>
    </form>
  )
}

function DirectoryResults({ userId, filters, limit, setLimit, controls, regional }: {
  userId: string
  filters: string
  limit: number
  setLimit: (limit: number) => void
  controls: React.ReactNode
  regional?: RegionalFilters
}) {
  const { t } = useTranslation()
  const pagination = useCursorPage([...directoryKey(userId), regional?.organizationId ?? null, regional?.regionId ?? null, filters], limit, ({ cursor, limit, signal }) => {
    const query = new URLSearchParams(filters)
    if (regional) {
      query.set("organization_id", regional.organizationId)
      query.set("regional_directorate_id", regional.regionId)
    }
    query.set("limit", String(limit))
    if (cursor) query.set("cursor", cursor)
    return fetchInstitutions(userId, query, signal)
  })
  const { query } = pagination
  return (
    <FilterLayout>
      <FilterHeading title={t(regional ? "territoryCenters" : "institutions")} headingAs={regional ? "h2" : "h1"} />
      {controls}
      <FilterPanel>
        <FilterResults filterKey={filters} limit={limit} loading={query.isFetching} page={pagination.page}>
          {query.isPending ? (
            <p className="p-4" role="status">{t("loading")}</p>
          ) : query.isError ? (
            <div className="flex flex-wrap items-center gap-3 p-4">
              <p role="alert">{t("requestError")}</p>
              <Button variant="outline" onClick={() => void query.refetch()}>{t("retry")}</Button>
            </div>
          ) : query.data.items.length === 0 ? (
            <Empty><EmptyHeader><EmptyTitle>{t("noInstitutionsFound")}</EmptyTitle></EmptyHeader></Empty>
          ) : (
            <table className="w-full text-left text-sm">
              <thead className="sticky top-0 border-b bg-background text-muted-foreground">
                <tr>
                  <th scope="col" className="px-4 py-3 font-medium">{t("institution")}</th>
                  <th scope="col" className="hidden px-4 py-3 font-medium sm:table-cell">{t(regional ? "territoryCircuit" : "organization")}</th>
                  <th scope="col" className="hidden px-4 py-3 font-medium lg:table-cell">{t("institutionType")}</th>
                  <th scope="col" className="px-4 py-3 font-medium">{t("directoryStatus")}</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {query.data.items.map(item => (
                  <tr key={item.id} className="hover:bg-muted/50">
                    <td className="min-w-0 px-4 py-3">
                      <Link className="break-words font-medium underline-offset-4 hover:underline focus-visible:underline" to={`/institutions/${item.id}`}>{item.name}</Link>
                      <div className="break-words text-xs text-muted-foreground sm:hidden">{regional ? item.circuit_name : item.organization_name}</div>
                      <div className="break-words text-xs text-muted-foreground lg:hidden">{item.institution_type}</div>
                      {item.official_code && <div className="text-xs text-muted-foreground">{item.official_code}</div>}
                      {regional?.management && <TerritorialCenterActions scope={{ userId, organizationId: regional.organizationId }}
                        institution={item} management={regional.management} />}
                    </td>
                    <td className="hidden px-4 py-3 sm:table-cell">{regional ? (item.circuit_name ?? t("territoryUnassigned")) : item.organization_name}</td>
                    <td className="hidden px-4 py-3 lg:table-cell">{item.institution_type}</td>
                    <td className="px-4 py-3"><StatusBadge status={item.status}>{t(`status_${item.status}`, item.status)}</StatusBadge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </FilterResults>
        <FilterPagination
          limit={limit}
          loading={query.isFetching}
          onLimitChange={setLimit}
          {...pagination}
        />
      </FilterPanel>
    </FilterLayout>
  )
}

export function InstitutionDirectoryPage() {
  const { session } = useAuth()
  if (!session) return null
  return <InstitutionDirectory key={session.user.id} userId={session.user.id} />
}

function InstitutionDirectory({ userId, regional }: {
  userId: string
  regional?: RegionalFilters
}) {
  const { params, limit, setLimit, apply, setCircuit, reset } = useDirectoryUrlFilters(Boolean(regional))
  return <DirectoryResults
    userId={userId}
    regional={regional}
    filters={params}
    limit={limit}
    setLimit={setLimit}
    controls={<DirectoryFilters userId={userId} apply={apply} regional={regional} initialFilters={params} setCircuit={setCircuit} reset={reset} />}
  />
}

export function RegionalInstitutionDirectory({ userId, regional }: { userId: string; regional: RegionalFilters }) {
  return <InstitutionDirectory userId={userId} regional={regional} />
}
