import { queryOptions, useQueries } from "@tanstack/react-query"
import { z } from "zod"
import { api } from "../../services/http"
import { institutionSchema } from "../../services/institutional"
import { classroomManagementOptions } from "../../services/classroom"

const scope = z.object({ id: z.guid(), name: z.string(), status: z.string() })
const organizationScope = scope.extend({
  organization_type: z.enum(["MEP", "INA", "PRIVATE", "OTHER"]).optional(),
  can_manage_catalog: z.boolean().optional(),
  can_read_academic_directory: z.boolean().optional(),
  can_register_teachers: z.boolean().optional(),
})
const institutionScope = scope.extend({
  has_teacher_role: z.boolean().optional(),
  can_manage_academic: z.boolean().optional(),
  has_guardian_role: z.boolean().optional(),
  guardian_only: z.boolean().optional(),
})
const context = z.object({ organizations: z.array(organizationScope), institutions: z.array(institutionScope) })
export type WorkspaceContext = z.infer<typeof context>

export function studentRecordAccessOptions(institutionId: string, userId: string) {
  return queryOptions({
    queryKey: ["own-attendance", institutionId, userId],
    queryFn: ({ signal }) => api(
      `/institutions/${institutionId}/my/attendance`,
      userId,
      z.array(z.object({ occurs_on: z.string(), status: z.enum(["present", "absent", "late"]), justified: z.boolean() })),
      { signal },
    ),
    retry: false,
  })
}

export function useManagedInstitutions(institutions: readonly z.infer<typeof institutionScope>[], userId: string) {
  // Older responses do not include the permission hint.
  const unchecked = institutions.filter(item => item.can_manage_academic === undefined)
  const queries = useQueries({ queries: unchecked.map(item => classroomManagementOptions(item.id, userId)) })
  const allowed = new Set(unchecked.filter((_, index) => queries[index]?.data?.manage).map(item => item.id))
  return {
    managed: institutions.filter(item => item.can_manage_academic ?? allowed.has(item.id)),
    checking: queries.some(query => query.isPending),
  }
}
const directoryPage = z.object({
  items: z.array(institutionSchema.extend({
    institution_type: z.string(),
    organization_name: z.string(),
    official_code: z.string().nullable(),
    circuit_id: z.guid().nullish(),
    circuit_name: z.string().nullish(),
  })),
  next_cursor: z.string().nullable(),
})

export const territoryUnit = z.object({ id: z.guid(), code: z.string(), name: z.string() })
const management = z.object({
  grant: z.boolean(), assign: z.boolean(), review: z.boolean(), create_center: z.boolean(),
  propose: z.boolean(), director: z.boolean(),
})
const regionalDirectory = z.object({
  items: z.array(territoryUnit), can_manage_catalog: z.boolean(), can_view_unassigned: z.boolean(),
  can_manage_territory: z.boolean().optional(),
  can_read_academic_directory: z.boolean().optional(),
  management: management.optional(),
})
const regionalDetail = territoryUnit.extend({ circuits: z.array(territoryUnit), can_manage_territory: z.boolean().optional(), management: management.optional() })

export type TerritoryUnit = z.infer<typeof territoryUnit>
export type TerritoryManagement = z.infer<typeof management>

export function regionalDirectoryOptions(userId: string, organizationId: string) {
  return queryOptions({
    queryKey: ["regional-directory", userId, organizationId],
    queryFn: ({ signal }) => api(`/organizations/${organizationId}/regional-directorates`, userId, regionalDirectory, { signal }),
  })
}

export function regionalDetailOptions(userId: string, organizationId: string, regionId: string) {
  return queryOptions({
    queryKey: ["regional-directorate", userId, organizationId, regionId],
    queryFn: ({ signal }) => api(`/organizations/${organizationId}/regional-directorates/${regionId}`, userId, regionalDetail, { signal }),
  })
}

export const regionalPath = (organizationId: string, regionId: string) =>
  `/organizations/${organizationId}/regional-directorates/${regionId}`

export type DirectoryInstitution = z.infer<typeof directoryPage>["items"][number]

export function contextOptions(userId: string) {
  return queryOptions({
    queryKey: ["my-context", userId],
    queryFn: ({ signal }) => api("/me/context", userId, context, { signal }),
  })
}

export function platformCapabilitiesOptions(userId: string) {
  return queryOptions({
    queryKey: ["platform-capabilities", userId],
    queryFn: ({ signal }) => api("/me/platform-capabilities", userId,
      z.object({ can_verify_organizations: z.boolean() }), { signal }),
  })
}

export function isFamilyOnly(data: z.infer<typeof context> | undefined, platformVerifier: boolean) {
  return !!data && !platformVerifier && !data.organizations.length && !!data.institutions.length
    && data.institutions.every(institution => institution.guardian_only)
}

export const directoryKey = (userId: string) => ["institution-directory", userId] as const

export function fetchInstitutions(userId: string, params: URLSearchParams, signal: AbortSignal) {
  return api(`/me/institution-directory?${params}`, userId, directoryPage, { signal })
}

export function directoryPresenceOptions(userId: string) {
  return queryOptions({
    queryKey: [...directoryKey(userId), "presence"],
    queryFn: ({ signal }) => fetchInstitutions(userId, new URLSearchParams({ limit: "1" }), signal),
    select: (page) => page.items.length > 0,
  })
}
