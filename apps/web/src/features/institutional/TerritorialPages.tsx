import { ArrowRight01Icon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Link, Navigate, useParams } from "react-router-dom"
import { isRouteAccessDenied } from "../../routes/workspace-access"
import { z } from "zod"
import { Button, buttonVariants } from "@workspace/ui/components/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@workspace/ui/components/empty"
import { PageHeading } from "../../components/WorkspaceUI"
import { useAuth } from "../auth/provider"
import { ApiError } from "../../services/http"
import { contextOptions, regionalDetailOptions, regionalDirectoryOptions, regionalPath } from "./directory"
import { RegionalInstitutionDirectory } from "./InstitutionDirectoryPage"
import { CreateTerritoryUnit } from "./CreateTerritoryUnit"
import { RegisterTerritorialCenter, TerritorialManagementPanels } from "./TerritorialManagement"

function TerritoryError({ error, retry }: { error: unknown; retry: () => void }) {
  const { t } = useTranslation()
  const denied = error instanceof ApiError && (error.status === 403 || error.status === 404)
  return <div className="flex flex-wrap items-center gap-3">
    <p role="alert" className="text-sm text-destructive">{t(denied ? "territoryUnavailable" : "requestError")}</p>
    {!denied && <Button variant="outline" onClick={retry}>{t("retry")}</Button>}
  </div>
}

export function MepOrganizationPage({ id, name, userId }: { id: string; name: string; userId: string }) {
  const { t } = useTranslation()
  const directory = useQuery(regionalDirectoryOptions(userId, id))
  return <>
    <Link className="w-fit text-sm underline underline-offset-4" to="/">{t("overview")}</Link>
    <PageHeading title={name} action={<div className="flex flex-wrap gap-2">
      {directory.data?.can_read_academic_directory && <Link className={buttonVariants({ variant: "outline" })}
        to={`/organizations/${id}/academic-oversight`}>{t("academicOversight")}</Link>}
      {directory.data?.management?.create_center && <RegisterTerritorialCenter scope={{ userId, organizationId: id }} direct />}
    </div>} />
    {directory.isPending ? <p role="status">{t("loading")}</p> : directory.isError ? (
      <TerritoryError error={directory.error} retry={() => void directory.refetch()} />
    ) : <>
      <Card role="region" aria-labelledby="regional-directorates-title">
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <CardTitle><h2 id="regional-directorates-title">{t("territoryRegions")}</h2></CardTitle>
            {directory.data.can_manage_territory && <CreateTerritoryUnit userId={userId} organizationId={id} />}
          </div>
          <CardDescription>{t("territoryChooseRegion")}</CardDescription>
        </CardHeader>
        <CardContent>
          {directory.data.items.length ? (
            <ul className="divide-y">
              {directory.data.items.map(region => <li key={region.id}>
                <Link className="flex min-h-12 items-center gap-3 rounded-md px-2 py-3 hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring" to={regionalPath(id, region.id)}>
                  <span className="min-w-0 flex-1 break-words font-medium">{region.name}</span>
                  <span className="max-w-24 break-all text-sm text-muted-foreground">{region.code}</span>
                  <HugeiconsIcon icon={ArrowRight01Icon} aria-hidden="true" className="size-4 shrink-0 text-muted-foreground" />
                </Link>
              </li>)}
            </ul>
          ) : (
            <Empty><EmptyHeader><EmptyTitle>{t("territoryNoRegions")}</EmptyTitle><EmptyDescription>{t("territoryNoRegionsHelp")}</EmptyDescription></EmptyHeader></Empty>
          )}
        </CardContent>
      </Card>
      {directory.data.can_view_unassigned && (
        <Link to={`/organizations/${id}/unassigned-institutions`} className="w-fit text-sm underline underline-offset-4">
          {t("territoryUnassignedCenters")}
        </Link>
      )}
      {directory.data.management && <TerritorialManagementPanels scope={{ userId, organizationId: id }}
        management={directory.data.management} regions={directory.data.items} />}
      <a className="w-fit text-sm underline underline-offset-4" href="https://mep.go.cr/transparencia-institucional/informacion-institucional/organigrama">{t("territorial.organizationChart")}</a>
    </>}
  </>
}

export function RegionalDirectoratePage() {
  const { t } = useTranslation()
  const { session } = useAuth()
  const { organizationId, regionId } = useParams()
  const userId = session?.user.id ?? ""
  const valid = Boolean(userId && z.guid().safeParse(organizationId).success && z.guid().safeParse(regionId).success)
  const context = useQuery({ ...contextOptions(userId), enabled: valid })
  const region = useQuery({ ...regionalDetailOptions(userId, organizationId ?? "", regionId ?? ""), enabled: valid })
  if (!valid || !organizationId || !regionId) return <p role="alert">{t("invalidId")}</p>
  if (isRouteAccessDenied(region.error, true)) return <Navigate to="/" replace />
  const organization = context.data?.organizations.find(item => item.id === organizationId)
  const management = region.data?.management

  return <>
    <nav aria-label={t("territoryPath")} className="flex flex-wrap items-center gap-2 text-sm">
      <Link to={`/organizations/${organizationId}`} className="underline underline-offset-4">{organization?.name ?? t("organization")}</Link>
      <span aria-hidden="true">/</span>
      <span aria-current="page" className="text-muted-foreground">{region.data?.name ?? t("territoryRegion")}</span>
    </nav>
    <PageHeading title={region.data?.name ?? t("territoryRegion")} action={
      <div className="flex flex-wrap gap-2">
        {region.data?.can_manage_territory && <CreateTerritoryUnit key={regionId} userId={userId} organizationId={organizationId} regionId={regionId} />}
        {region.data?.circuits.length && (management?.create_center || management?.propose) ? (
          <RegisterTerritorialCenter key={`register-${regionId}`} scope={{ userId, organizationId }} circuits={region.data.circuits} direct={management.create_center} />
        ) : null}
      </div>
    } />
    {region.isPending ? <p role="status">{t("loading")}</p> : region.isError ? (
      <TerritoryError error={region.error} retry={() => void region.refetch()} />
    ) : <RegionalInstitutionDirectory
      key={`${userId}/${organizationId}/${regionId}`}
      userId={userId}
      regional={{ organizationId, regionId, circuits: region.data.circuits, management }}
    />}
  </>
}
