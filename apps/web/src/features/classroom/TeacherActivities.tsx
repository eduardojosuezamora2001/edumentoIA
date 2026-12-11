import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "react-router-dom"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button, buttonVariants } from "@workspace/ui/components/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
import { PendingButton } from "../../components/PendingButton"
import { activitySchema, classroomOptions, pathFor, send, type ClassroomListItem } from "../../services/classroom"
import { api } from "../../services/http"

const libraryItem = z.object({
  id: z.guid(), group_id: z.guid(), title: z.string(), kind: z.string(), status: z.string(),
})
type LibraryItem = z.infer<typeof libraryItem>
const pageSize = 20

function activityLink(institution: string, group: string, activity: string) {
  return `/institutions/${institution}/classrooms/${group}?activity=${activity}`
}

export function TeacherActivities({ institution, token }: { institution: string; token: string }) {
  const { t } = useTranslation("classroom")
  const [page, setPage] = useState(0)
  const rooms = useQuery(classroomOptions(institution, token))
  const activities = useQuery({
    queryKey: ["teacher-activities", institution, token, page],
    queryFn: ({ signal }) => api(
      `${pathFor(institution)}/teacher-library/activities?limit=${pageSize + 1}&offset=${page * pageSize}`,
      token, z.array(libraryItem), { signal },
    ),
  })
  const assigned = rooms.data?.filter(room => room.teacher) ?? []

  return <div className="grid gap-4">
    {activities.isPending || rooms.isPending ? <p role="status">{t("loading")}</p>
      : activities.isError || rooms.isError ? <p role="alert">{t("requestError")}</p>
      : activities.data.length === 0 ? <p>{t("emptyActivities")}</p>
      : <ul className="grid gap-3 sm:grid-cols-2">
        {activities.data.slice(0, pageSize).map(activity => {
          const source = assigned.find(room => room.id === activity.group_id)
          const targets = source?.level_id && source.subject_id ? assigned.filter(room =>
            room.id !== source.id && room.status !== "closed" &&
            room.level_id === source.level_id && room.subject_id === source.subject_id) : []
          return <li key={activity.id} className="grid gap-3 rounded-lg border bg-card p-4">
            <div>
              <h3 className="break-words font-semibold">{activity.title}</h3>
              <p className="text-sm text-muted-foreground">
                {[source?.subject_name, source?.level_name, source?.code, t(activity.kind), t(activity.status)].filter(Boolean).join(" · ")}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link className={buttonVariants({ variant: "outline", size: "sm" })}
                to={activityLink(institution, activity.group_id, activity.id)}>{t("openActivity")}</Link>
              <ReuseDialog institution={institution} token={token} activity={activity} targets={targets} />
            </div>
          </li>
        })}
      </ul>}
    {(page > 0 || (activities.data?.length ?? 0) > pageSize) && <div className="flex gap-2">
      <Button type="button" variant="outline" disabled={page === 0} onClick={() => setPage(page - 1)}>{t("previous")}</Button>
      <Button type="button" variant="outline" disabled={(activities.data?.length ?? 0) <= pageSize} onClick={() => setPage(page + 1)}>{t("next")}</Button>
    </div>}
  </div>
}

function ReuseDialog({ institution, token, activity, targets }: {
  institution: string
  token: string
  activity: LibraryItem
  targets: ClassroomListItem[]
}) {
  const { t } = useTranslation("classroom")
  const cache = useQueryClient()
  const [chosen, setChosen] = useState<string[]>([])
  const reuse = useMutation({
    mutationFn: () => send(`${pathFor(institution)}/activities/${activity.id}/reuse`, token, z.array(activitySchema), { group_ids: chosen }),
    onSuccess: async copies => {
      await Promise.all([
        cache.invalidateQueries({ queryKey: ["teacher-activities", institution] }),
        ...copies.map(copy => cache.invalidateQueries({ queryKey: ["classroom", institution, copy.group_id] })),
      ])
    },
  })
  return <Dialog onOpenChange={open => {
    if (open && !reuse.isPending) {
      reuse.reset()
      setChosen([])
    }
  }}>
    <DialogTrigger render={<Button type="button" variant="outline" size="sm" />}>{t("reuseActivity")}</DialogTrigger>
    <DialogContent className="max-h-[85dvh] overflow-y-auto">
      <DialogHeader>
        <DialogTitle>{t("reuseActivity")}</DialogTitle>
        <DialogDescription>{t("reuseActivityDescription")}</DialogDescription>
      </DialogHeader>
      {reuse.data ? <ul className="grid gap-2">
        {reuse.data.map(copy => <li key={copy.id}>
          <Link className={buttonVariants({ variant: "outline", size: "sm" })}
            to={activityLink(institution, copy.group_id, copy.id)}>
            {t("openActivityInGroup", { group: targets.find(target => target.id === copy.group_id)?.code })}
          </Link>
        </li>)}
      </ul> : targets.length ? <>
        <fieldset className="grid gap-2" disabled={reuse.isPending}>
          <legend className="mb-2 font-medium">{t("sections")}</legend>
          {targets.map(room => <label key={room.id} className="flex items-center gap-3 rounded-md border p-3">
            <input type="checkbox" checked={chosen.includes(room.id)}
              disabled={chosen.length >= 20 && !chosen.includes(room.id)}
              onChange={event => {
                const checked = event.target.checked
                setChosen(current => checked ? [...current, room.id] : current.filter(id => id !== room.id))
              }} />
            {room.code}
          </label>)}
        </fieldset>
        {reuse.isError && <p role="alert">{t("requestError")}</p>}
        <PendingButton type="button" pending={reuse.isPending} disabled={!chosen.length} onClick={() => reuse.mutate()}>
          {t("reuseActivitySave")}
        </PendingButton>
      </> : <p>{t("reuseActivityNoGroups")}</p>}
    </DialogContent>
  </Dialog>
}
