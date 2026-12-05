import { createParser, parseAsNumberLiteral, parseAsStringLiteral, useQueryStates } from "nuqs"
import { z } from "zod"

const uuid = createParser({ parse: value => z.guid().safeParse(value).success ? value.toLowerCase() : null, serialize: value => value })
const text = (max: number) => createParser({ parse: value => value.trim().slice(0, max) || null, serialize: value => value })
const statuses = ["active", "pending_setup", "suspended", "archived"] as const
const sizes = [10, 20, 50, 100] as const
const parsers = {
  search: text(100),
  organization_id: uuid,
  institution_type: text(80),
  status: parseAsStringLiteral(statuses),
  circuit_id: uuid,
  limit: parseAsNumberLiteral(sizes).withDefault(20),
}

export function useDirectoryUrlFilters(regional: boolean) {
  const [filters, setFilters] = useQueryStates(parsers)
  const params = new URLSearchParams()
  for (const key of ["search", "institution_type", "status"] as const) {
    if (filters[key]) params.set(key, filters[key])
  }
  if (!regional && filters.organization_id) params.set("organization_id", filters.organization_id)
  if (regional && filters.circuit_id) params.set("circuit_id", filters.circuit_id)
  return {
    params: params.toString(),
    limit: filters.limit,
    setLimit: (limit: number) => { if (sizes.some(size => size === limit)) void setFilters({ limit: limit as typeof sizes[number] }) },
    setCircuit: (circuitId: string) => void setFilters({ circuit_id: uuid.parse(circuitId) }),
    apply: (form: FormData) => {
      const value = (name: string) => String(form.get(name) ?? "")
      void setFilters({
        search: parsers.search.parse(value("search")),
        organization_id: regional ? null : uuid.parse(value("organization_id")),
        institution_type: parsers.institution_type.parse(value("institution_type")),
        status: parsers.status.parse(value("status")),
      })
    },
    reset: () => void setFilters({ search: null, organization_id: null, institution_type: null, status: null, circuit_id: null }),
  }
}
