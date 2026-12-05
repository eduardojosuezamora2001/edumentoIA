import { PendingButton } from "../../components/PendingButton"
import { useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { z } from "zod"
import { useAuth } from "../auth/provider"
import { api, ApiError } from "../../services/http"
import { requestSchema } from "../../services/institutional"
import { TerritorialDelegations } from "./TerritorialManagement"
import { PageHeading } from "../../components/WorkspaceUI"

const entity = z.object({ id: z.guid(), status: z.string() })
const organization = entity.extend({ name: z.string(), organization_type: z.string() })
const control = "min-h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"

export function AdminPage() {
  const { t } = useTranslation()
  const { session } = useAuth()
  const cache = useQueryClient()
  const token = session?.user.id ?? ""
  const [name, setName] = useState("")
  const [kind, setKind] = useState<"MEP" | "INA" | "PRIVATE" | "OTHER">("OTHER")
  const [evidence, setEvidence] = useState("")
  const [decisionReason, setDecisionReason] = useState("")
  const [selected, setSelected] = useState("")
  const [organizationId, setOrganizationId] = useState("")
  const [authorityEmail, setAuthorityEmail] = useState("")
  const [authorityEvidence, setAuthorityEvidence] = useState("")
  const [centralGrant, setCentralGrant] = useState(false)
  const organizations = useQuery({ queryKey: ["admin-organizations", session?.user.id], enabled: !!token, queryFn: () => api("/admin/organizations", token, z.array(organization)) })
  const selectingMep = organizations.data?.some(item => item.id === organizationId && item.organization_type === "MEP")
  const requests = useQuery({
    queryKey: ["admin-requests", session?.user.id],
    enabled: !!token,
    queryFn: () => api("/organization-requests", token, z.array(requestSchema)),
  })
  const create = useMutation({
    mutationFn: () => api("/organizations", token, entity, { method: "POST", body: JSON.stringify({ name: name.trim(), organization_type: kind, evidence_ref: evidence.trim() }) }),
    onSuccess: () => { setName(""); setEvidence(""); void cache.invalidateQueries({ queryKey: ["admin-organizations"] }) },
  })
  const grant = useMutation({
    mutationFn: async () => {
      const profile = await api("/admin/profiles/lookup", token, z.object({ id: z.guid(), email: z.string().nullable() }), { method: "POST", body: JSON.stringify({ email: authorityEmail.trim().toLowerCase() }) })
      if (centralGrant) {
        return api(`/organizations/${organizationId}/territorial-grants`, token, z.object({ id: z.guid() }), {
          method: "POST", body: JSON.stringify({ user_id: profile.id, profile: "mep_central", evidence_ref: authorityEvidence.trim() }),
        })
      }
      return api(`/organizations/${organizationId}/authorities`, token, entity, { method: "POST", body: JSON.stringify({ user_id: profile.id, evidence_ref: authorityEvidence.trim() }) })
    },
    onSuccess: () => {
      setAuthorityEmail("")
      setAuthorityEvidence("")
      if (centralGrant) void cache.invalidateQueries({ queryKey: ["territorial-management", token, organizationId] })
    },
  })
  const decide = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "approve" | "reject" }) => api(`/organization-requests/${id}/${action}`, token, entity, { method: "POST", ...(action === "reject" ? { body: JSON.stringify({ reason: decisionReason.trim() }) } : {}) }),
    onSuccess: () => { setSelected(""); setDecisionReason(""); void cache.invalidateQueries({ queryKey: ["admin-requests"] }) },
  })

  if (requests.isPending) return <p role="status">{t("loading")}</p>
  if (requests.isError) return <p role="alert">{requests.error instanceof ApiError && requests.error.status === 403 ? t("adminForbidden") : t("requestError")}</p>
  return <div className="flex flex-col gap-5">
    <PageHeading title={t("adminTitle")} description={t("adminScopeHint")} />
    <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="admin-requests-heading">
      <h2 id="admin-requests-heading" className="mb-3 text-lg font-medium">{t("pendingRequests")}</h2>
      {requests.data.length ? <ul className="space-y-4">{requests.data.map(request => <li key={request.id} className="rounded-md border border-border p-4">
        <p className="font-medium">{request.proposed_name} · {request.organization_type}</p>
        <p className="break-words text-sm text-muted-foreground">{t("evidence")}: {request.evidence_ref}</p>
        <div className="mt-3 flex flex-wrap gap-2"><PendingButton pending={decide.isPending} pendingAction="sending" variant="success" type="button" onClick={() => decide.mutate({ id: request.id, action: "approve" })}>{t("approveRequest")}</PendingButton><Button variant="destructive" type="button" onClick={() => setSelected(selected === request.id ? "" : request.id)}>{t("rejectRequest")}</Button></div>
        {selected === request.id && <form className="mt-3 flex flex-wrap items-end gap-2" onSubmit={(event: FormEvent) => { event.preventDefault(); if (decisionReason.trim().length >= 5) decide.mutate({ id: request.id, action: "reject" }) }}><label className="min-w-0 flex-1 text-sm">{t("reason")}<input className={control} minLength={5} maxLength={1000} required value={decisionReason} onChange={event => setDecisionReason(event.target.value)} /></label><PendingButton pending={decide.isPending} variant="destructive" type="submit">{t("confirmReject")}</PendingButton></form>}
      </li>)}</ul> : <p role="status" className="text-sm text-muted-foreground">{t("empty")}</p>}
      {decide.isError && <p role="alert" className="mt-3 text-sm text-destructive">{t("adminDecisionError")}</p>}{decide.isSuccess && <p role="status" className="mt-3 text-sm">{t("saved")}</p>}
    </section>
    <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="admin-organizations-heading">
      <h2 id="admin-organizations-heading" className="mb-3 text-lg font-medium">{t("organizations")}</h2>
      {organizations.isPending ? <p role="status">{t("loading")}</p> : organizations.isError ? <p role="alert">{t("requestError")}</p> : <>
        <label className="text-sm">{t("organization")}
          <select className={control} value={organizationId} onChange={event => { setOrganizationId(event.target.value); setCentralGrant(false); grant.reset() }}>
            <option value="">{t("selectOrganization")}</option>
            {organizations.data.map(item => <option key={item.id} value={item.id}>{item.name} ({item.organization_type}) — {item.id}</option>)}
          </select>
        </label>
        {organizations.data.length === 0 && <p className="mt-2 text-sm text-muted-foreground">{t("emptyOrganizations")}</p>}
        {organizationId && <form className="mt-4 grid gap-3 sm:grid-cols-2" onSubmit={event => { event.preventDefault(); if (z.email().safeParse(authorityEmail).success && authorityEvidence.trim().length >= (centralGrant ? 5 : 3)) grant.mutate() }}>
          <h3 className="sm:col-span-2 font-medium">{t("grantAuthority")}</h3>
          <p className="sm:col-span-2 text-sm text-muted-foreground">{t("authorityHint")}</p>
          <label className="text-sm">{t("email")}<input type="email" className={control} required value={authorityEmail} onChange={event => setAuthorityEmail(event.target.value)} /></label>
          <label className="text-sm">{t("evidence")}<input className={control} required minLength={centralGrant ? 5 : 3} maxLength={1000} value={authorityEvidence} onChange={event => setAuthorityEvidence(event.target.value)} /></label>
          {selectingMep && <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input type="checkbox" checked={centralGrant} onChange={event => { setCentralGrant(event.target.checked); grant.reset() }} />
            {t("territorial.grantCentral")}
          </label>}
          <PendingButton pending={grant.isPending} type="submit" className="w-fit">{t("grantAuthority")}</PendingButton>
          {grant.isError && <p role="alert" className="sm:col-span-2 text-sm text-destructive">{t("authorityError")}</p>}
          {grant.isSuccess && <p role="status" className="sm:col-span-2 text-sm">{t("saved")}</p>}
        </form>}
      </>}
    </section>
    {selectingMep && <TerritorialDelegations scope={{ userId: token, organizationId }} platform />}
    <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="admin-create-heading">
      <h2 id="admin-create-heading" className="mb-3 text-lg font-medium">{t("registerVerifiedOrganization")}</h2>
      <p className="mb-3 text-sm text-muted-foreground">{t("adminEvidenceHint")}</p>
      <form className="grid gap-3 sm:grid-cols-2" onSubmit={(event: FormEvent) => { event.preventDefault(); if (name.trim().length >= 2 && evidence.trim().length >= 3) create.mutate() }}>
        <label className="text-sm">{t("name")}<input className={control} minLength={2} maxLength={200} required value={name} onChange={event => setName(event.target.value)} /></label>
        <label className="text-sm">{t("type")}<select className={control} value={kind} onChange={event => setKind(event.target.value as typeof kind)}><option value="MEP">MEP</option><option value="INA">INA</option><option value="PRIVATE">{t("private")}</option><option value="OTHER">{t("other")}</option></select></label>
        <label className="text-sm sm:col-span-2">{t("evidence")}<input className={control} minLength={3} maxLength={1000} required value={evidence} onChange={event => setEvidence(event.target.value)} /></label>
        <PendingButton pending={create.isPending} pendingAction="saving" type="submit" className="w-fit">{t("create")}</PendingButton>
      </form>
      {create.isError && <p role="alert" className="mt-3 text-sm text-destructive">{t("requestError")}</p>}
      {create.data && <div role="status" className="mt-3 text-sm">
        <p>{t("saved")} {t("organizationId")}: <span className="break-all font-mono">{create.data.id}</span></p>
        <p className="mt-1 text-muted-foreground">{t("adminOrganizationAccessHint")}</p>
      </div>}
    </section>
  </div>
}
