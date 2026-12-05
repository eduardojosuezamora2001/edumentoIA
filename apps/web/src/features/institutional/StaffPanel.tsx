import { PendingButton } from "../../components/PendingButton"
import { useId, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { z } from "zod"
import { StatusBadge } from "../../components/StatusBadge"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { FormDialog, useActionConfirmation } from "../../components/WorkspaceUI"
import { api, ApiError } from "../../services/http"
import { staffSchema } from "../../services/institutional"

const staffRole = z.enum(["administrator", "teacher", "student", "guardian"])
const capabilitiesSchema = z.object({ invite_roles: z.array(staffRole) })
const entity = z.object({ id: z.guid(), status: z.string() })
const invitation = entity.extend({ token: z.string() })
type Action = "suspend" | "reactivate" | "revokeStaff"

export function StaffPanel({ institutionId, userId }: { institutionId: string; userId: string }) {
  const { t } = useTranslation()
  const id = useId()
  const cache = useQueryClient()
  const confirmation = useActionConfirmation()
  const [open, setOpen] = useState(false)
  const path = `/institutions/${institutionId}`
  const queryKey = ["staff", userId, institutionId] as const
  const members = useQuery({ queryKey, queryFn: ({ signal }) => api(`${path}/staff`, userId, z.array(staffSchema), { signal }) })
  const capabilities = useQuery({
    queryKey: ["staff-capabilities", userId, institutionId],
    queryFn: ({ signal }) => api(`${path}/staff-capabilities`, userId, capabilitiesSchema, { signal }),
    enabled: members.isSuccess,
  })
  const invite = useMutation({
    mutationFn: (body: { email: string; role_name: string }) => api(`${path}/staff-invitations`, userId, invitation, { method: "POST", body: JSON.stringify(body) }),
    onSuccess: () => { setOpen(false); toast.success(t("saved")) },
  })
  const update = useMutation({
    mutationFn: ({ memberId, action }: { memberId: string; action: Action }) => action === "revokeStaff"
      ? api(`${path}/staff/${memberId}/revoke`, userId, entity, { method: "POST" })
      : api(`${path}/staff/${memberId}`, userId, entity, { method: "PATCH", body: JSON.stringify({ status: action === "suspend" ? "suspended" : "active" }) }),
    onSuccess: async () => { await cache.invalidateQueries({ queryKey }); toast.success(t("saved")) },
    onError: error => toast.error(t(error instanceof ApiError && error.status === 403 ? "forbidden" : "requestError")),
  })
  const roles = capabilities.data?.invite_roles ?? []
  if (members.isPending) return <p role="status">{t("loading")}</p>
  if (members.isError) return members.error instanceof ApiError && members.error.status === 403
    ? <p className="text-sm text-muted-foreground">{t("staffAccessLimited")}</p>
    : <p role="alert">{t("requestError")}</p>

  return <div className="flex flex-col gap-4">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="text-lg font-medium">{t("staff")}</h2>
      {roles.length > 0 && <FormDialog open={open} onOpenChange={value => { if (value) invite.reset(); setOpen(value) }} title={t("inviteStaff")} trigger={t("inviteStaff")} pending={invite.isPending}>
        <form className="flex flex-col gap-4" onSubmit={event => {
          event.preventDefault()
          const data = new FormData(event.currentTarget)
          const email = z.email().safeParse(data.get("email"))
          const role = staffRole.safeParse(data.get("role"))
          if (email.success && role.success && roles.includes(role.data)) invite.mutate({ email: email.data, role_name: role.data })
        }}>
          <FieldGroup>
            <Field><FieldLabel htmlFor={`${id}-email`}>{t("email")}</FieldLabel><Input id={`${id}-email`} name="email" type="email" required /></Field>
            <Field><FieldLabel htmlFor={`${id}-role`}>{t("academic:role")}</FieldLabel>
              <NativeSelect id={`${id}-role`} name="role" className="w-full" defaultValue={roles.includes("teacher") ? "teacher" : roles[0]}>
                {roles.map(role => <NativeSelectOption key={role} value={role}>{t(`academic:${role}`)}</NativeSelectOption>)}
              </NativeSelect>
            </Field>
          </FieldGroup>
          {invite.isError && <p role="alert" className="text-sm text-destructive">{t(invite.error instanceof ApiError && invite.error.status === 403 ? "forbidden" : "requestError")}</p>}
          <PendingButton pending={invite.isPending} pendingAction="sending" type="submit" className="self-start">{t("invite")}</PendingButton>
        </form>
      </FormDialog>}
    </div>
    {capabilities.isError && <p role="alert" className="text-sm">{t("requestError")}</p>}
    {invite.data && <p role="status" className="text-sm">{t("invitationToken")} <code className="break-all">{invite.data.token}</code></p>}
    {members.data.length ? <ul className="divide-y">
      {members.data.map(member => {
        const label = member.display_name ?? member.email ?? member.user_id
        const actions: Action[] = []
        if (member.can_suspend) actions.push("suspend")
        if (member.can_reactivate) actions.push("reactivate")
        if (member.can_revoke) actions.push("revokeStaff")
        return <li key={member.id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
          <div className="flex min-w-0 flex-col gap-1">
            <p className="break-all font-medium">{label}</p>
            {member.display_name && member.email && <p className="break-all text-muted-foreground">{member.email}</p>}
            {member.roles.length > 0 && <p className="text-muted-foreground">{member.roles.map(role => t(role === "director" ? "director" : `academic:${role}`, role)).join(" · ")}</p>}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={member.status}>{t(`status_${member.status}`, member.status)}</StatusBadge>
            {actions.map(action => <PendingButton pending={update.isPending} key={action} size="sm" variant={action === "reactivate" ? "success" : action === "revokeStaff" ? "destructive" : "warning"}
              aria-label={`${t(action)} ${label}`} onClick={() => confirmation.ask(t("staffActionConfirmation", { action: t(action), member: label }), () => update.mutate({ memberId: member.id, action }), action === "reactivate" ? "success" : action === "revokeStaff")}
            >{t(action)}</PendingButton>)}
          </div>
        </li>
      })}
    </ul> : <p role="status" className="text-sm text-muted-foreground">{t("emptyStaff")}</p>}
    {confirmation.dialog}
  </div>
}
