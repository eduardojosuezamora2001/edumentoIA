import { InstitutionRegistrationTabs, InstitutionTypeField, institutionTypeInput, readInstitutionLocation } from "./InstitutionLocation"
import { PendingButton } from "../../components/PendingButton"
import { useId, useRef, useState, type FormEvent, type ReactNode } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { z } from "zod"
import { Badge } from "@workspace/ui/components/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { FormDialog } from "../../components/WorkspaceUI"
import { api, ApiError } from "../../services/http"
import { directoryKey, regionalDetailOptions, regionalDirectoryOptions, type TerritoryManagement, type TerritoryUnit } from "./directory"

type Scope = { userId: string; organizationId: string }
const root = (scope: Scope) => "/organizations/" + scope.organizationId
const key = (scope: Scope) => ["territorial-management", scope.userId, scope.organizationId]
const idResult = z.object({ id: z.guid() })
const reasonSchema = z.string().trim().min(5).max(1000)
const grants = z.array(idResult.extend({
  profile: z.enum(["mep_central", "mep_regional", "mep_circuit"]),
  user_id: z.guid().nullish(), regional_directorate_id: z.guid().nullable(), circuit_id: z.guid().nullable(),
  expires_at: z.string().nullable(), revoked_at: z.string().nullable(),
}))
const proposals = z.array(idResult.extend({
  status: z.enum(["pending", "approved", "rejected"]),
  reason: z.string(),
  resolution_reason: z.string().nullable(),
  result_id: z.guid().nullable(),
  payload: z.discriminatedUnion("kind", [
    z.object({ kind: z.literal("register"), institution: z.object({ name: z.string(), institution_type: z.string(), official_code: z.string().nullish(), circuit_id: z.guid() }) }),
    z.object({ kind: z.literal("assign"), institution_id: z.guid(), circuit_id: z.guid() }),
    z.object({ kind: z.literal("director"), institution_id: z.guid(), candidate_user_id: z.guid() }),
  ]),
}))

function TextField({ name, label, min = 0, max, required = true, type = "text" }: {
  name: string; label: string; min?: number; max?: number; required?: boolean; type?: string
}) {
  const id = useId()
  return <Field><FieldLabel htmlFor={id}>{label}</FieldLabel>
    <Input id={id} name={name} type={type} minLength={min} maxLength={max} required={required} />
  </Field>
}

function UnitSelect({ units, name, label, onChange }: {
  units: TerritoryUnit[]; name: string; label: string; onChange?: (value: string) => void
}) {
  const id = useId()
  const { t } = useTranslation()
  return <Field><FieldLabel htmlFor={id}>{label}</FieldLabel>
    <NativeSelect id={id} name={name} className="w-full" required defaultValue="" onChange={event => onChange?.(event.target.value)}>
      <NativeSelectOption value="">{t("territorial.choose")}</NativeSelectOption>
      {units.map(item => <NativeSelectOption value={item.id} key={item.id}>{item.name} · {item.code}</NativeSelectOption>)}
    </NativeSelect>
  </Field>
}

function TerritoryPicker({ scope, chooseCircuit = true }: { scope: Scope; chooseCircuit?: boolean }) {
  const { t } = useTranslation()
  const [region, setRegion] = useState("")
  const directory = useQuery(regionalDirectoryOptions(scope.userId, scope.organizationId))
  const detail = useQuery({ ...regionalDetailOptions(scope.userId, scope.organizationId, region), enabled: chooseCircuit && Boolean(region) })
  if (directory.isPending) return <p role="status">{t("loading")}</p>
  if (directory.isError) return <p role="alert">{t("requestError")}</p>
  return <>
    <UnitSelect units={directory.data.items} name="region_id" label={t("territoryRegion")} onChange={setRegion} />
    {chooseCircuit && region && (detail.isPending ? <p role="status">{t("loading")}</p> : detail.isError ?
      <p role="alert">{t("requestError")}</p> : <UnitSelect key={region} units={detail.data.circuits} name="circuit_id" label={t("territoryCircuit")} />)}
  </>
}

function Action({ scope, title, context, path, build, children, tone, withKey = false, wide, submitLabel }: {
  scope: Scope
  title: string
  context?: string
  path: string
  build: (field: (name: string) => string) => object
  children: ReactNode
  withKey?: boolean
  wide?: boolean
  submitLabel?: string
  tone?: "success" | "destructive"
}) {
  const { t } = useTranslation()
  const cache = useQueryClient()
  const [open, setOpen] = useState(false)
  const [invalid, setInvalid] = useState(false)
  const idempotency = useRef("")
  const save = useMutation({
    mutationFn: (payload: object) => api(path, scope.userId, idResult, {
      method: "POST",
      headers: withKey ? { "Idempotency-Key": idempotency.current } : {},
      body: JSON.stringify(payload),
    }),
    onSuccess: async () => {
      setOpen(false)
      toast.success(t("saved"))
      await Promise.all([
        cache.invalidateQueries({ queryKey: key(scope) }),
        cache.invalidateQueries({ queryKey: directoryKey(scope.userId) }),
        cache.invalidateQueries({ queryKey: ["institutions", scope.userId, scope.organizationId] }),
        cache.invalidateQueries({ queryKey: ["institution-detail"] }),
        cache.invalidateQueries({ queryKey: ["director-transfers", scope.userId] }),
      ])
    },
  })
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    try {
      const payload = build(name => String(data.get(name) ?? "").trim())
      setInvalid(false)
      save.mutate(payload)
    } catch (error) {
      if (!(error instanceof z.ZodError)) throw error
      setInvalid(true)
    }
  }
  const status = save.error instanceof ApiError ? save.error.status : undefined
  return <FormDialog open={open} title={title} trigger={title} triggerVariant={tone} description={context} pending={save.isPending} wide={wide}
    onOpenChange={value => {
      if (value) {
        if (withKey) idempotency.current = crypto.randomUUID()
        save.reset()
        setInvalid(false)
      }
      setOpen(value)
    }}>
    {open && <form className="flex flex-col gap-4" onSubmit={submit}>
      <FieldGroup>{children}</FieldGroup>
      {invalid && <p role="alert" className="text-sm text-destructive">{t("territorial.invalid")}</p>}
      {save.isError && <p role="alert" className="text-sm text-destructive">{t(
        status === 403 || status === 404 ? "territoryUnavailable" : status === 409 ? "territorial.conflict" : "requestError"
      )}</p>}
      <PendingButton pending={save.isPending} pendingAction={submitLabel ? "saving" : "sending"} type="submit" variant={tone} className="self-start">{submitLabel ?? t("submit")}</PendingButton>
    </form>}
  </FormDialog>
}

export function RegisterTerritorialCenter({ scope, circuits, direct }: { scope: Scope; circuits?: TerritoryUnit[]; direct: boolean }) {
  const { t } = useTranslation()
  return <Action scope={scope} wide title={t(direct ? "createInstitution" : "territorial.proposeRegistration")}
    submitLabel={direct ? t("create") : undefined}
    path={root(scope) + (direct ? "/institutions" : "/territorial-proposals")} withKey={direct}
    build={field => {
      const institution = {
        circuit_id: z.guid().parse(field("circuit_id")), name: z.string().min(2).max(200).parse(field("name")),
        institution_type: institutionTypeInput.parse(field("institution_type")),
        ...readInstitutionLocation(field),
      }
      return direct ? institution : { kind: "register", institution, reason: reasonSchema.parse(field("reason")) }
    }}>
    <InstitutionRegistrationTabs>
      <TextField name="name" label={t("name")} min={2} max={200} />
      <InstitutionTypeField />
      {circuits ? <UnitSelect units={circuits} name="circuit_id" label={t("territoryCircuit")} /> : <TerritoryPicker scope={scope} />}
      {!direct && <TextField name="reason" label={t("reason")} min={5} max={1000} />}
    </InstitutionRegistrationTabs>
  </Action>
}

export function TerritorialCenterActions({ scope, institution, management }: {
  scope: Scope; institution: { id: string; name: string; status: string }; management: TerritoryManagement
}) {
  const { t } = useTranslation()
  if (!["active", "pending_setup"].includes(institution.status)) return null
  const proposed = !management.assign
  return <div className="mt-2 flex flex-wrap gap-2">
    {(management.assign || management.propose) && <Action scope={scope} context={institution.name}
      title={t(proposed ? "territorial.proposeAssignment" : "territorial.assign")}
      path={root(scope) + (proposed ? "/territorial-proposals" : "/institutions/" + institution.id + "/circuit-assignment")}
      build={field => ({
        circuit_id: z.guid().parse(field("circuit_id")), reason: reasonSchema.parse(field("reason")),
        ...(proposed ? { kind: "assign", institution_id: institution.id } : {}),
      })}>
      <TerritoryPicker scope={scope} />
      <TextField name="reason" label={t("reason")} min={5} max={1000} />
    </Action>}
    {(management.director || management.propose) && <Action scope={scope} context={institution.name}
      title={t(management.director ? "requestDirector" : "territorial.proposeDirector")}
      path={management.director ? "/institutions/" + institution.id + "/director-transfers" : root(scope) + "/territorial-proposals"}
      build={field => ({
        candidate_user_id: z.guid().parse(field("candidate")), reason: reasonSchema.parse(field("reason")),
        ...(management.director ? {} : { kind: "director", institution_id: institution.id }),
      })}>
      <TextField name="candidate" label={t("candidateId")} max={36} />
      <TextField name="reason" label={t("reason")} min={5} max={1000} />
    </Action>}
  </div>
}

function GrantForm({ scope }: { scope: Scope }) {
  const { t } = useTranslation()
  const id = useId()
  const [profile, setProfile] = useState("mep_regional")
  return <Action scope={scope} title={t("territorial.grant")} path={root(scope) + "/territorial-grants"}
    build={field => ({
      user_id: z.guid().parse(field("user")), profile,
      regional_directorate_id: profile === "mep_regional" ? z.guid().parse(field("region_id")) : null,
      circuit_id: profile === "mep_circuit" ? z.guid().parse(field("circuit_id")) : null,
      evidence_ref: reasonSchema.parse(field("evidence")),
      expires_at: field("expiry") ? new Date(field("expiry")).toISOString() : null,
    })}>
    <TextField name="user" label={t("territorial.user")} max={36} />
    <Field><FieldLabel htmlFor={id}>{t("territorial.profile")}</FieldLabel>
      <NativeSelect id={id} className="w-full" value={profile} onChange={event => setProfile(event.target.value)}>
        <NativeSelectOption value="mep_regional">{t("territorial.mep_regional")}</NativeSelectOption>
        <NativeSelectOption value="mep_circuit">{t("territorial.mep_circuit")}</NativeSelectOption>
      </NativeSelect>
    </Field>
    <TerritoryPicker key={profile} scope={scope} chooseCircuit={profile === "mep_circuit"} />
    <TextField name="evidence" label={t("territorial.evidence")} min={5} max={1000} />
    <TextField name="expiry" label={t("territorial.expiry")} type="datetime-local" required={false} />
  </Action>
}

export function TerritorialDelegations({ scope, regions = [], platform = false }: {
  scope: Scope; regions?: TerritoryUnit[]; platform?: boolean
}) {
  const { t, i18n } = useTranslation()
  const grantsList = useQuery({
    queryKey: [...key(scope), "grants"],
    queryFn: ({ signal }) => api(root(scope) + "/territorial-grants", scope.userId, grants, { signal }),
  })
  const items = (grantsList.data ?? []).filter(grant => !platform || grant.profile === "mep_central")
  return <Card>
      <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
        <CardTitle><h2>{t("territorial.delegations")}</h2></CardTitle>
        {!platform && <GrantForm scope={scope} />}
      </CardHeader>
      <CardContent>
        {grantsList.isPending ? <p role="status">{t("loading")}</p> : grantsList.isError ? <p role="alert">{t("requestError")}</p> :
          items.length ? <ul className="divide-y">{items.map(grant => {
            const regionName = regions.find(region => region.id === grant.regional_directorate_id)?.name
            const active = !grant.revoked_at && (!grant.expires_at || new Date(grant.expires_at).valueOf() > grantsList.dataUpdatedAt)
            return <li key={grant.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
              <div className="min-w-0 text-sm">
                <p className="font-medium">{t("territorial." + grant.profile)} <Badge variant="outline">{t(grant.revoked_at ? "territorial.revoked" : active ? "status_active" : "territorial.expired")}</Badge></p>
                <p className="break-all text-muted-foreground">{grant.user_id}</p>
                {(regionName || grant.circuit_id) && <p className="break-all">{regionName ?? grant.circuit_id}</p>}
                {grant.expires_at && <time dateTime={grant.expires_at}>{new Date(grant.expires_at).toLocaleString(i18n.language)}</time>}
              </div>
              {active && (platform || grant.profile !== "mep_central") && grant.user_id !== scope.userId && <Action scope={scope}
                title={t("territorial.revoke")} context={grant.user_id ?? undefined}
                path={root(scope) + "/territorial-grants/" + grant.id + "/revoke"}
                build={field => ({ reason: reasonSchema.parse(field("reason")) })}>
                <TextField name="reason" label={t("reason")} min={5} max={1000} />
              </Action>}
            </li>
          })}</ul> : <p>{t("territorial.noGrants")}</p>}
      </CardContent>
  </Card>
}

export function TerritorialManagementPanels({ scope, management, regions }: {
  scope: Scope; management: TerritoryManagement; regions: TerritoryUnit[]
}) {
  const { t } = useTranslation()
  const requests = useQuery({
    queryKey: [...key(scope), "proposals"], enabled: management.review || management.propose,
    queryFn: ({ signal }) => api(root(scope) + "/territorial-proposals", scope.userId, proposals, { signal }),
  })
  return <>
    {management.grant && <TerritorialDelegations scope={scope} regions={regions} />}
    {(management.review || management.propose) && <Card>
      <CardHeader><CardTitle><h2>{t("territorial.proposals")}</h2></CardTitle></CardHeader>
      <CardContent>
        {requests.isPending ? <p role="status">{t("loading")}</p> : requests.isError ? <p role="alert">{t("requestError")}</p> :
          requests.data.length ? <ul className="divide-y">{requests.data.map(proposal => {
            const payload = proposal.payload
            return <li key={proposal.id} className="flex flex-wrap justify-between gap-3 py-3">
              <div className="min-w-0 text-sm">
                <p className="font-medium">{t("territorial.kind." + payload.kind)} <Badge variant={proposal.status === "approved" ? "success" : proposal.status === "rejected" ? "destructive" : "warning"}>{t("territorial.state." + proposal.status)}</Badge></p>
                <p className="break-words">{proposal.reason}</p>
                {payload.kind === "register" ? <p>{payload.institution.name} · {payload.institution.institution_type} {payload.institution.official_code}</p> :
                  <p className="break-all">{t("institution")} {payload.institution_id}</p>}
                {payload.kind !== "director" && <p className="break-all">{t("territoryCircuit")} {payload.kind === "register" ? payload.institution.circuit_id : payload.circuit_id}</p>}
                {payload.kind === "director" && <p className="break-all">{t("candidateId")} {payload.candidate_user_id}</p>}
                {proposal.resolution_reason && <p className="break-words text-muted-foreground">{proposal.resolution_reason}</p>}
                {proposal.status === "approved" && proposal.result_id && <p className="break-all">{t("territorial.result")} {proposal.result_id}</p>}
              </div>
              {management.review && proposal.status === "pending" && <div className="flex flex-wrap items-start gap-2">
                {(["approve", "reject"] as const).map(decision => <Action key={decision} scope={scope} title={t("territorial." + decision)}
                  tone={decision === "approve" ? "success" : "destructive"}
                  context={t("territorial.kind." + payload.kind)}
                  path={root(scope) + "/territorial-proposals/" + proposal.id + "/review"}
                  build={field => ({ decision, reason: reasonSchema.parse(field("reason")) })}>
                  <TextField name="reason" label={t("reason")} min={5} max={1000} />
                </Action>)}
              </div>}
            </li>
          })}</ul> : <p>{t("territorial.noProposals")}</p>}
      </CardContent>
    </Card>}
  </>
}
