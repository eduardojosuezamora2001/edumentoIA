import { useDeferredValue, useId, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
import { Input } from "@workspace/ui/components/input"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { api, ApiError } from "../../services/http"
import { contextOptions } from "../institutional/directory"
import { centerDetailsSchema, InstitutionDetails } from "../institutional/InstitutionLocation"
import { FilterLayout, FilterPanel, FilterResults } from "../../components/FilterLayout"

type StaffRole = { institution_id: string | null; center: string; role: string; status: string }
const supportedRoles = ["teacher", "administrator", "director"]
const centersSchema = z.array(z.object({ id: z.guid(), name: z.string() }))
const resultSchema = z.object({ id: z.guid(), status: z.string() })

export function StaffMobilityForm({ base, token, profileId, email, roles }: {
  base: string; token: string; profileId: string; email: string | null; roles: StaffRole[]
}) {
  const { t } = useTranslation("common")
  const queryClient = useQueryClient()
  const formId = useId()
  const [source, setSource] = useState("")
  const [search, setSearch] = useState("")
  const [destination, setDestination] = useState<z.infer<typeof centersSchema>[number]>()
  const [draft, setDraft] = useState<typeof destination>()
  const [open, setOpen] = useState(false)
  const [page, setPage] = useState(1)
  const [initialRole, setInitialRole] = useState("teacher")
  const [mode, setMode] = useState("assign")
  const [reason, setReason] = useState("")
  const term = useDeferredValue(search.trim())
  const choices = roles.filter(role => role.institution_id && role.status === "active" && supportedRoles.includes(role.role))
  const context = useQuery({ ...contextOptions(token) })
  const organizationId = base.split("/")[2]
  const unassignedTeacher = !choices.length && roles.some(role => role.role === "teacher" && role.status === "unassigned")
  const selected = unassignedTeacher
    ? { institution_id: null, center: "", role: initialRole, status: "unassigned" }
    : choices.find(role => `${role.institution_id}:${role.role}` === source)
  const canManage = !unassignedTeacher || Boolean(context.data?.organizations.some(item => item.id === organizationId && item.can_register_teachers))
  const assignedOnboarding = useQuery({
    queryKey: ["mep-teacher-onboarding-assignment", base, token, profileId],
    queryFn: ({ signal }) => api(`${base}/teacher-accounts?search=${encodeURIComponent(email ?? "")}&activation_status=activated&assignment_status=unassigned&limit=100`, token,
      z.array(z.object({ id: z.guid(), profile_id: z.guid().nullable(), institution_id: z.guid().nullable() })), { signal }),
    enabled: unassignedTeacher && canManage,
    select: items => items.find(item => item.profile_id === profileId && item.institution_id === null),
  })
  const centers = useQuery({
    queryKey: ["staff-mobility-centers", base, token, term, page],
    queryFn: ({ signal }) => api(`${base}/centers?limit=21&offset=${(page - 1) * 20}&search=${encodeURIComponent(term)}`, token, centersSchema, { signal }),
    enabled: open,
  })
  const candidates = centers.data?.slice(0, 20).filter(center => center.id !== selected?.institution_id) ?? []
  const details = useQuery({
    queryKey: ["staff-mobility-center-details", base, token, draft?.id],
    queryFn: ({ signal }) => api(`${base}/centers/${draft?.id}`, token, centerDetailsSchema, { signal }),
    enabled: open && Boolean(draft),
  })
  const mutation = useMutation({
    mutationFn: async (assignment: { source_id: string; destination_id: string; role: string; mode: string; reason: string }): Promise<boolean> =>
      assignment.source_id === "onboarding"
        ? api(`/organizations/${organizationId}/temporary-teachers/${assignedOnboarding.data?.id}/institution`, token,
          z.object({ onboarding_id: z.guid(), institution_id: z.guid(), assigned: z.literal(true) }),
          { method: "POST", body: JSON.stringify({ institution_id: assignment.destination_id, role: assignment.role }) }).then(result => result.assigned && assignment.role !== "director")
        : api(`${base}/staff/employees/${profileId}/assignments`, token, resultSchema, {
          method: "POST", body: JSON.stringify(assignment),
        }).then(result => result.status === "active"),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["academic-oversight-person"] }),
        queryClient.invalidateQueries({ queryKey: ["academic-oversight"] }),
      ])
    },
  })
  if ((!choices.length && !unassignedTeacher && !mutation.isSuccess) || !canManage) return null
  return <form className="mt-5 grid max-w-xl gap-3 border-t pt-4" onSubmit={event => {
    event.preventDefault()
    if (!selected || !destination || (unassignedTeacher && !assignedOnboarding.data) || mutation.isPending) return
    mutation.mutate({
      source_id: selected.institution_id ?? "onboarding",
      destination_id: destination.id,
      role: selected.role,
      mode: selected.role === "administrator" ? "move" : selected.role === "director" ? "assign" : mode,
      reason: reason.trim(),
    })
  }}>
    <h3 className="font-semibold">{t("staffMobility.title")}</h3>
    <fieldset disabled={mutation.isPending} className="grid gap-3">
      {choices.length > 0 && <label className="grid gap-1" htmlFor={`${formId}-source`}>{t("staffMobility.source")}
        <NativeSelect id={`${formId}-source`} required value={source} onChange={event => {
          setSource(event.target.value)
          setDestination(undefined)
          mutation.reset()
        }}>
          <NativeSelectOption value="">{t("staffMobility.select")}</NativeSelectOption>
          {choices.map(role => <NativeSelectOption key={`${role.institution_id}:${role.role}`} value={`${role.institution_id}:${role.role}`}>
            {role.center} · {t(`oversightRole.${role.role}`)}
          </NativeSelectOption>)}
        </NativeSelect>
      </label>}
      {selected && <>
        <Dialog open={open} onOpenChange={value => {
          setOpen(value)
          if (value) { setDraft(destination); setSearch(""); setPage(1) }
        }}>
          <DialogTrigger render={<Button type="button" variant="outline" className="h-auto w-fit max-w-full whitespace-normal text-left" />}>
            {destination ? `${t("staffMobility.destination")}: ${destination.name}` : t("staffMobility.search")}
          </DialogTrigger>
          <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-2xl">
            <DialogHeader><DialogTitle>{t("staffMobility.search")}</DialogTitle></DialogHeader>
            <FilterLayout>
              <Input aria-label={t("staffMobility.search")} type="search" maxLength={100} value={search}
                onChange={event => { setSearch(event.target.value); setPage(1) }} />
              <FilterPanel>
                <FilterResults filterKey={term} limit={20} page={page} loading={centers.isFetching}>
                  {centers.isError ? <p role="alert">{t("requestError")}</p>
                    : centers.isPending ? <p role="status">{t("loading")}</p>
                    : candidates.length ? <ul className="divide-y">
                        {candidates.slice(0, 20).map(center => <li key={center.id}>
                          <label className="flex cursor-pointer items-center gap-3 p-3">
                            <input type="radio" name={`${formId}-center`} checked={draft?.id === center.id} onChange={() => setDraft(center)} />
                            {center.name}
                          </label>
                        </li>)}
                      </ul> : <p className="p-3">{t("oversightNoResults")}</p>}
                </FilterResults>
              </FilterPanel>
              <div className="flex justify-between gap-2">
                <Button type="button" variant="outline" disabled={page === 1 || centers.isFetching} onClick={() => setPage(page - 1)}>{t("previous", { defaultValue: "Anterior" })}</Button>
                <Button type="button" variant="outline" disabled={centers.data?.length !== 21 || centers.isFetching} onClick={() => setPage(page + 1)}>{t("next", { defaultValue: "Siguiente" })}</Button>
              </div>
            </FilterLayout>
            {draft && (details.isPending ? <p role="status">{t("loading")}</p>
              : details.isError ? <p role="alert">{t("requestError")}</p>
              : <InstitutionDetails center={details.data} />)}
            <Button type="button" disabled={!draft} onClick={() => { setDestination(draft); setOpen(false) }}>{t("confirm", { defaultValue: "Confirmar" })}</Button>
          </DialogContent>
        </Dialog>
        {unassignedTeacher && assignedOnboarding.isError && <p role="alert">{t("requestError")}</p>}
        {unassignedTeacher && assignedOnboarding.isSuccess && !assignedOnboarding.data && <p role="alert">{t("staffMobility.onboardingUnavailable")}</p>}
        {unassignedTeacher && <label className="grid gap-1" htmlFor={`${formId}-role`}>{t("staffMobility.institutionRole")}
          <NativeSelect id={`${formId}-role`} value={initialRole} onChange={event => setInitialRole(event.target.value)}>
            {supportedRoles.map(role => <NativeSelectOption key={role} value={role}>{t(`staffMobility.${role}Role`)}</NativeSelectOption>)}
          </NativeSelect>
        </label>}
        {!unassignedTeacher && selected.role === "teacher" && <label className="grid gap-1" htmlFor={`${formId}-mode`}>{t("staffMobility.mode")}
          <NativeSelect id={`${formId}-mode`} value={unassignedTeacher ? "assign" : mode} onChange={event => setMode(event.target.value)}>
            <NativeSelectOption value="assign">{t("staffMobility.assign")}</NativeSelectOption>
            <NativeSelectOption value="move" disabled={unassignedTeacher}>{t("staffMobility.move")}</NativeSelectOption>
          </NativeSelect>
        </label>}
        {!unassignedTeacher && <p className="text-sm text-muted-foreground">{t(`staffMobility.${selected.role === "teacher" ? mode : selected.role}Help`)}</p>}
        <label className="grid gap-1" htmlFor={`${formId}-reason`}>{t("staffMobility.reason")}
          <Input id={`${formId}-reason`} minLength={5} maxLength={1000} required value={reason} onChange={event => setReason(event.target.value)} />
        </label>
        <Button className="w-fit" type="submit" disabled={!destination || reason.trim().length < 5 || (unassignedTeacher && !assignedOnboarding.data)}>
          {t(selected.role === "director" ? "staffMobility.request" : "staffMobility.save")}
        </Button>
      </>}
    </fieldset>
    {mutation.isError && <p role="alert">{t(mutation.error instanceof ApiError && mutation.error.status === 409
      ? "staffMobility.conflict" : "requestError")}</p>}
    {mutation.isSuccess && <p role="status">{t(mutation.data ? "staffMobility.saved" : "staffMobility.requested")}</p>}
  </form>
}
