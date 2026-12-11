import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Card, CardContent, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { Badge } from "@workspace/ui/components/badge"
import { Input } from "@workspace/ui/components/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { api } from "../../services/http"
import { PageHeading } from "../../components/WorkspaceUI"
import { useAuth } from "./provider"

const card = z.object({ name: z.string().nullable(), has_avatar: z.boolean() })
const profile = card.extend({
  email: z.string().nullable(), identity_number: z.string().nullable(), birth_date: z.string().nullable(),
  can_edit_avatar: z.boolean().default(false),
  platform_roles: z.array(z.string()), is_student: z.boolean(),
  unassigned_roles: z.array(z.string()).default([]),
  scopes: z.array(z.object({ id: z.guid(), name: z.string(), status: z.string(), scope: z.string(), roles: z.array(z.string()) })),
})
const url = z.object({ url: z.url() })
const credentials = z.array(z.object({
  id: z.guid(), title: z.string(), institution: z.string(), issued_on: z.string(), kind: z.enum(["certificate", "diploma"]),
}))

export const profileCardOptions = (user: string) => ({
  queryKey: ["profile-card", user],
  queryFn: ({ signal }: { signal: AbortSignal }) => api("/me/profile/card", user, card, { signal }),
})

export const accountProfileOptions = (user: string) => ({
  queryKey: ["account-profile", user], enabled: !!user,
  queryFn: ({ signal }: { signal: AbortSignal }) => api("/me/profile", user, profile, { signal }),
})

export function AccountAvatar({ user, name, hasAvatar, large }: {
  user: string; name: string; hasAvatar: boolean; large?: boolean
}) {
  const avatar = useQuery({
    queryKey: ["profile-avatar", user],
    enabled: hasAvatar,
    queryFn: ({ signal }) => api("/me/profile/avatar", user, url, { signal }),
  })
  const size = large ? "size-20 text-2xl" : "size-8 text-xs"
  return <span aria-hidden="true" className={`relative grid shrink-0 place-items-center overflow-hidden rounded-lg bg-folio-jade font-semibold text-folio-jade-ink ${size}`}>
    {name.trim().split(/\s+/).slice(0, 2).map(word => word[0]).join("").toUpperCase() || "?"}
    {avatar.data && <img src={avatar.data.url} alt="" className="absolute inset-0 size-full object-cover" />}
  </span>
}

export function AccountProfile() {
  const { t } = useTranslation()
  const user = useAuth().session?.user.id ?? ""
  const cache = useQueryClient()
  const account = useQuery(accountProfileOptions(user))
  const upload = useMutation({
    mutationFn: (file: File) => api("/me/profile/avatar", user, z.object({ saved: z.boolean() }),
      { method: "PUT", body: file, headers: { "Content-Type": file.type } }),
    onSuccess: async () => {
      await Promise.all(["account-profile", "profile-card", "profile-avatar"].map(key =>
        cache.invalidateQueries({ queryKey: [key, user] })))
    },
  })
  const data = account.data
  return <div className="grid gap-5">
    <PageHeading title={t("accountProfile.title")} />
    {account.isPending && <p role="status">{t("loading")}</p>}
    {account.isError && <p role="alert">{t("accountProfile.error")}</p>}
    {data && <Tabs defaultValue="details">
      <TabsList variant="line">
        <TabsTrigger value="details">{t("accountProfile.details")}</TabsTrigger>
        {(data.is_student || data.scopes.some(scope => scope.roles.includes("student"))) &&
          <TabsTrigger value="credentials">{t("accountProfile.credentials")}</TabsTrigger>}
      </TabsList>
      <TabsContent value="details" className="grid gap-4 pt-4">
        <Card>
          <CardHeader><CardTitle>{data.name ?? t("accountProfile.title")}</CardTitle></CardHeader>
          <CardContent className="grid gap-5 sm:grid-cols-[auto_1fr]">
            <AccountAvatar user={user} name={data.name ?? data.email ?? ""} hasAvatar={data.has_avatar} large />
            <div className="grid gap-4">
              <dl className="grid gap-4 sm:grid-cols-3">
                {([["email", data.email], ["birthDate", data.birth_date], ["identity", data.identity_number]] as const).map(([key, value]) =>
                  <div key={key}><dt className="text-sm text-muted-foreground">{t(`accountProfile.${key}`)}</dt><dd className="break-words">{value ?? t("accountProfile.unavailable")}</dd></div>)}
              </dl>
              {data.can_edit_avatar && <label className="grid max-w-sm gap-2 text-sm">
                {t("accountProfile.photo")}
                <Input type="file" accept="image/jpeg,image/png" disabled={upload.isPending}
                  onChange={event => { const file = event.target.files?.[0]; if (file) upload.mutate(file); event.target.value = "" }} />
              </label>}
              {upload.isPending && <p role="status">{t("loading")}</p>}
              {upload.isError && <p role="alert">{t("accountProfile.error")}</p>}
            </div>
          </CardContent>
        </Card>
        <h2 className="text-lg font-semibold">{t("accountProfile.memberships")}</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          {data.scopes.map(scope => <RoleCard key={scope.id} title={scope.name} roles={scope.roles} />)}
          {!!data.platform_roles.length && <RoleCard title={t("accountProfile.platform")} roles={data.platform_roles} />}
          {!!data.unassigned_roles.length && <RoleCard title={t("accountProfile.pendingAssignment")} roles={data.unassigned_roles} />}
        </div>
        {!data.scopes.length && !data.platform_roles.length && !data.unassigned_roles.length && <p>{t("accountProfile.noRoles")}</p>}
      </TabsContent>
      <TabsContent value="credentials" className="pt-4"><Credentials user={user} /></TabsContent>
    </Tabs>}
  </div>
}

function RoleCard({ title, roles }: { title: string; roles: string[] }) {
  const { t } = useTranslation()
  return <Card>
    <CardHeader><CardTitle>{title}</CardTitle></CardHeader>
    <CardContent className="flex flex-wrap gap-2">
      {roles.map(role => <Badge key={role} variant="secondary">{t(`accountProfile.roles.${role}`, { defaultValue: role.replaceAll("_", " ") })}</Badge>)}
    </CardContent>
  </Card>
}

function Credentials({ user }: { user: string }) {
  const { t } = useTranslation()
  const list = useQuery({ queryKey: ["my-credentials", user],
    queryFn: ({ signal }) => api("/me/credentials", user, credentials, { signal }) })
  const download = useMutation({
    mutationFn: (id: string) => api(`/me/credentials/${id}/source`, user, url),
    onSuccess: result => window.location.assign(result.url),
  })
  if (list.isPending) return <p role="status">{t("loading")}</p>
  if (list.isError) return <p role="alert">{t("accountProfile.error")}</p>
  if (!list.data.length) return <p>{t("accountProfile.noCredentials")}</p>
  return <div className="grid gap-3 sm:grid-cols-2">
    {list.data.map(item => <Card key={item.id}>
      <CardHeader><CardTitle>{item.title}</CardTitle></CardHeader>
      <CardContent className="grid gap-2">
        <p className="text-sm text-muted-foreground">{item.institution} · {item.issued_on} · {t(`accountProfile.${item.kind}`)}</p>
        <Button type="button" variant="outline" className="w-fit" disabled={download.isPending} onClick={() => download.mutate(item.id)}>
          {t("accountProfile.openDocument")}
        </Button>
      </CardContent>
    </Card>)}
    {download.isError && <p role="alert">{t("accountProfile.error")}</p>}
  </div>
}
