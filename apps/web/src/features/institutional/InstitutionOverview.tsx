import { Fragment } from "react"
import { StatusBadge } from "../../components/StatusBadge"
import { Breadcrumb, BreadcrumbItem, BreadcrumbList, BreadcrumbPage, BreadcrumbSeparator } from "@workspace/ui/components/breadcrumb"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Link } from "react-router-dom"
import { z } from "zod"
import { useAuth } from "../auth/provider"
import { api, ApiError } from "../../services/http"
import { regionalPath } from "./directory"

const detail = z.object({
  id: z.guid(), name: z.string(), institution_type: z.string(), status: z.string(),
  governing_organization_id: z.guid(), director_user_id: z.guid().nullable(),
  organization_name: z.string().optional(), regional_directorate_id: z.guid().nullish(),
  regional_directorate_name: z.string().nullish(), circuit_id: z.guid().nullish(),
  circuit_name: z.string().nullish(), can_browse_region: z.boolean().optional(),
})

export function useInstitutionDetail(id: string) {
  const { session } = useAuth()
  return useQuery({
    queryKey: ["institution-detail", id, session?.user.id],
    enabled: z.guid().safeParse(id).success && !!session,
    queryFn: ({ signal }) => api(`/institutions/${id}`, session!.user.id, detail, { signal }),
  })
}

type InstitutionDetail = z.infer<typeof detail>

export function InstitutionBreadcrumb({ data }: { data?: InstitutionDetail }) {
  const { t } = useTranslation()
  const region = data?.regional_directorate_id ? regionalPath(data.governing_organization_id, data.regional_directorate_id) : null
  const trail = [{ label: t("overview"), to: "/" }]
  if (data?.organization_name) trail.push({ label: data.organization_name, to: data.can_browse_region ? "/organizations/" + data.governing_organization_id : "" })
  if (data?.regional_directorate_name) trail.push({ label: data.regional_directorate_name, to: data.can_browse_region && region ? region : "" })
  if (data?.circuit_name) trail.push({ label: data.circuit_name, to: data.can_browse_region && region && data.circuit_id ? region + "?circuit_id=" + data.circuit_id : "" })
  return <Breadcrumb aria-label={t("territoryPath")}>
    <BreadcrumbList>
      {trail.map((item, index) => <Fragment key={index}>
        <BreadcrumbItem>{item.to ? <Link className="hover:underline" to={item.to}>{item.label}</Link> : item.label}</BreadcrumbItem>
        <BreadcrumbSeparator />
      </Fragment>)}
      <BreadcrumbItem><BreadcrumbPage>{data?.name ?? t("institution")}</BreadcrumbPage></BreadcrumbItem>
    </BreadcrumbList>
  </Breadcrumb>
}

export function InstitutionOverview({ query }: { query: ReturnType<typeof useInstitutionDetail> }) {
  const { t } = useTranslation()
  if (query.isPending) return <p role="status">{t("loading")}</p>
  if (query.isError) return <p role="alert">{t(query.error instanceof ApiError && query.error.status === 403 ? "forbidden" : "requestError")}</p>
  const data = query.data
  return <section aria-label={t("overview")} className="rounded-lg border border-border bg-card p-5">
    <p className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
      <span>{t("institutionType")}: {data.institution_type}</span>
      <StatusBadge status={data.status}>{t("status_" + data.status, data.status)}</StatusBadge>
    </p>
    <p className="mt-2 text-sm">{t("director")}: {data.director_user_id ?? t("directorUnassigned")}</p>
  </section>
}
