import { PendingButton } from "../../components/PendingButton"
import { toast } from "sonner"
import { FormDialog, PageHeading } from "../../components/WorkspaceUI"
import { useState } from "react"
import { Link, Navigate, useParams } from "react-router-dom"
import { isRouteAccessDenied } from "../../routes/workspace-access"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { MepOrganizationPage } from "./TerritorialPages"
import { TerritorialCenterActions } from "./TerritorialManagement"
import { useAuth } from "../auth/provider"
import { api } from "../../services/http"
import { institutionInput, institutionSchema } from "../../services/institutional"
import { OrganizationActions } from "./OrganizationActions"
import { contextOptions, regionalDirectoryOptions, type TerritoryManagement } from "./directory"
import { Failure, Notice } from "../../components/RequestFeedback"
import { InstitutionRegistrationTabs, InstitutionTypeField, institutionTypeInput, readInstitutionLocation } from "./InstitutionLocation"

const inputClass = "w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
const panelClass = "rounded-lg border border-border bg-card p-5"

export function OrganizationPage({ unassigned = false }: { unassigned?: boolean }) {
  const { t } = useTranslation()
  const { organizationId: id } = useParams()
  const { session } = useAuth()
  const userId = session!.user.id
  const valid = z.guid().safeParse(id).success
  const context = useQuery({ ...contextOptions(userId), enabled: valid })
  const organization = context.data?.organizations.find(item => item.id === id)
  const isMep = organization?.organization_type === "MEP"
  const territory = useQuery({ ...regionalDirectoryOptions(userId, id ?? ""), enabled: valid && unassigned && isMep })
  if (!valid || !id) return <Notice error>{t("invalidId")}</Notice>
  if (context.isPending) return <Notice>{t("loading")}</Notice>
  if (context.isError) return <Failure error={context.error} />
  if (isMep && !unassigned) return <MepOrganizationPage id={id} name={organization.name} userId={userId} />
  if (unassigned) {
    if (!isMep) return <Navigate to="/" replace />
    if (territory.isPending) return <Notice>{t("loading")}</Notice>
    if (isRouteAccessDenied(territory.error, true)) return <Navigate to="/" replace />
    if (territory.isError) return <Failure error={territory.error} />
    if (!territory.data.can_view_unassigned) return <Navigate to="/" replace />
  }
  return <OrganizationInstitutions key={`${id}/${unassigned}`} id={id} organizationName={organization?.name} unassigned={unassigned}
    management={unassigned ? territory.data?.management : undefined} />
}

function OrganizationInstitutions({ id, organizationName, unassigned, management }: {
  id: string
  organizationName?: string
  unassigned: boolean
  management?: TerritoryManagement
}) {
  const { t } = useTranslation()
  const { session } = useAuth()
  const cache = useQueryClient()
  const [name, setName] = useState("")
  const [createOpen, setCreateOpen] = useState(false)
  const institutions = useQuery({
    queryKey: ["institutions", session?.user.id, id, { unassigned }],
    queryFn: ({signal}) => api(`/organizations/${id}/institutions${unassigned ? "?unassigned=true" : ""}`, session!.user.id, z.array(institutionSchema), { signal }),
  })
  const create = useMutation({
    mutationFn: (form: FormData) => api(`/organizations/${id}/institutions`, session!.user.id, institutionSchema, {
      method: "POST",
      headers: { "Idempotency-Key": crypto.randomUUID() },
      body: JSON.stringify({
        ...institutionInput.parse({ name, institution_type: institutionTypeInput.parse(form.get("institution_type")) }),
        ...readInstitutionLocation(key => String(form.get(key) ?? "")),
      }),
    }),
    onSuccess: () => {
      setName("")
      setCreateOpen(false)
      toast.success(t("saved"))
      void cache.invalidateQueries({ queryKey: ["institutions", session?.user.id, id] })
      void cache.invalidateQueries({ queryKey: ["institution-directory", session?.user.id] })
    },
  })
  return <>
    <Link className="w-fit text-sm underline underline-offset-4" to={unassigned ? `/organizations/${id}` : "/"}>{unassigned ? organizationName ?? t("organization") : t("overview")}</Link>
    <PageHeading title={unassigned ? t("territoryUnassignedCenters") : organizationName ?? t("organization")} />
    {institutions.isPending ? <Notice>{t("loading")}</Notice> : institutions.isError ? <Failure error={institutions.error} /> : (
      <section className={panelClass}>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-medium">{t("institutions")}</h2>
          {!unassigned && <FormDialog open={createOpen} onOpenChange={setCreateOpen} title={t("createInstitution")} trigger={t("createInstitution")} pending={create.isPending} wide>
            <form className="grid gap-4 sm:grid-cols-2" onSubmit={event => { event.preventDefault(); create.mutate(new FormData(event.currentTarget)) }}>
              <InstitutionRegistrationTabs>
                <label className="block text-sm">{t("name")}<input className={inputClass} value={name} minLength={2} maxLength={200} onChange={event => setName(event.target.value)} required /></label>
                <InstitutionTypeField />
              </InstitutionRegistrationTabs>
              <PendingButton pending={create.isPending} pendingAction="saving" type="submit" className="w-fit">{t("create")}</PendingButton>
            </form>
            <Failure error={create.error} />
          </FormDialog>}
        </div>
        {institutions.data.length ? <ul className="divide-y">
          {institutions.data.map(item => <li key={item.id} className="py-3">
            <div className="flex flex-wrap justify-between gap-2">
              <Link className="font-medium underline underline-offset-4" to={`/institutions/${item.id}`}>{item.name}</Link>
              <span className="text-sm text-muted-foreground">{t(`status_${item.status}`, item.status)}</span>
            </div>
            <OrganizationActions institution={item} />
            {management?.assign && <TerritorialCenterActions scope={{ userId: session!.user.id, organizationId: id }}
              institution={item} management={{ ...management, director: false, propose: false }} />}
          </li>)}
        </ul> : <Notice>{t("emptyInstitutions")}</Notice>}
      </section>
    )}
  </>
}
