import { useId, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button, buttonVariants } from "@workspace/ui/components/button"
import { Link } from "react-router-dom"
import { CheckmarkCircle02Icon, Settings01Icon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
import { Input } from "@workspace/ui/components/input"
import { GradeCombobox } from "@workspace/ui/components/grade-combobox"
import { FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { Preview } from "./Preview"
import { PendingButton } from "../../components/PendingButton"
import { activitySchema, classroomOptions, pathFor, send, type ClassroomListItem } from "../../services/classroom"
import { api } from "../../services/http"

const libraryItem = z.object({
  id: z.guid(), group_id: z.guid(), title: z.string(), kind: z.string(), status: z.string(),
  subject_name: z.string(), subject_id: z.guid(), level_id: z.guid().nullable(),
  level_name: z.string().nullable(), starts_on: z.string(),
  instructions: z.string().nullable(), description: z.string().nullable(),
})
type LibraryItem = z.infer<typeof libraryItem>

export function TeacherActivities({ institution, token }: { institution: string; token: string }) {
  const { t } = useTranslation("classroom")
  const [page, setPage] = useState(0)
  const [pageSize, setPageSize] = useState(20)
  const [year, setYear] = useState("")
  const [grade, setGrade] = useState("")
  const gradeId = useId()
  const filters = new URLSearchParams()
  if (year) filters.set("year", year.slice(0, 4))
  if (/^\d{1,2}$/.test(grade)) filters.set("grade", grade)
  const rooms = useQuery(classroomOptions(institution, token))
  const activities = useQuery({
    queryKey: ["teacher-activities", institution, token, page, pageSize, filters.toString()],
    queryFn: ({ signal }) => api(
      `${pathFor(institution)}/teacher-library/activities?limit=${pageSize + 1}&offset=${page * pageSize}&${filters}`,
      token, z.array(libraryItem), { signal },
    ),
  })
  const assigned = rooms.data?.filter(room => room.teacher) ?? []

  return <FilterLayout presentation="cards">
    <div className="flex flex-wrap gap-3">
      <label className="grid gap-1">{t("teacherActivityYear")}
        <Input type="date" className="h-9" value={year} onChange={event => { setYear(event.target.value); setPage(0) }} />
      </label>
      <div className="grid min-w-44 gap-1">
        <label htmlFor={gradeId}>{t("teacherLibraryGrade")}</label>
        <GradeCombobox id={gradeId} value={grade} emptyLabel={t("teacherLibraryAllGrades")}
          options={[{ value: "", label: t("teacherLibraryAllGrades") },
            ...Array.from({ length: 12 }, (_, index) => ({ value: String(index + 1), label: String(index + 1) }))]}
          onChange={value => { setGrade(value); setPage(0) }} />
      </div>
    </div>
    <FilterPanel>
    <FilterResults filterKey={filters.toString()} limit={pageSize} page={page + 1} loading={activities.isPending}>
    {activities.isPending || rooms.isPending ? <p role="status">{t("loading")}</p>
      : activities.isError || rooms.isError ? <p role="alert">{t("requestError")}</p>
      : activities.data.length === 0 ? <p>{t("emptyActivities")}</p>
      : <ul className="grid gap-3 sm:grid-cols-2">
        {activities.data.slice(0, pageSize).map(activity => {
          const targets = activity.level_id ? assigned.filter(room =>
            room.id !== activity.group_id && room.status !== "closed" &&
            room.level_id === activity.level_id && room.subject_id === activity.subject_id) : []
          return <li key={activity.id} className="grid gap-3 rounded-lg border bg-card p-4">
            <div>
              <h3 className="break-words font-semibold">{activity.title}</h3>
              <p className="text-sm text-muted-foreground">
                {[activity.subject_name, activity.level_name, activity.starts_on.slice(0, 4)].filter(Boolean).join(" · ")}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Preview institution={institution} activity={activity.id} group={activity.group_id} token={token} />
              <ReuseDialog institution={institution} token={token} activity={activity} targets={targets} />
            </div>
          </li>
        })}
      </ul>}
    </FilterResults>
    <FilterPagination limit={pageSize} page={page + 1} loading={activities.isPending}
      hasPrevious={page > 0} hasNext={(activities.data?.length ?? 0) > pageSize}
      onLimitChange={size => { setPageSize(size); setPage(0) }}
      previous={() => setPage(page - 1)} next={() => setPage(page + 1)} />
    </FilterPanel>
  </FilterLayout>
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
        {reuse.data && <div className="mb-2 flex size-10 items-center justify-center rounded-full bg-success/15 text-success">
          <HugeiconsIcon icon={CheckmarkCircle02Icon} aria-hidden="true" />
        </div>}
        <DialogTitle>{t(reuse.data ? "reuseActivitySuccess" : "reuseActivity")}</DialogTitle>
        <DialogDescription>{reuse.data ? activity.title : t("reuseActivityDescription")}</DialogDescription>
      </DialogHeader>
      {reuse.data ? <ul className="grid gap-2">
        {reuse.data.map(copy => {
          const group = targets.find(target => target.id === copy.group_id)?.code ?? copy.group_id
          const query = new URLSearchParams({ activity: copy.id, mode: "settings" })
          return <li key={copy.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-card p-3">
            <div className="grid gap-1">
              <strong>{group}</strong>
              <span className="text-xs text-muted-foreground">{t("draft")}</span>
            </div>
            <Link className={buttonVariants({ size: "sm" })}
              to={`/institutions/${institution}/classrooms/${copy.group_id}?${query}`}
              target="_blank" rel="noopener noreferrer"
              aria-label={t("reuseActivityConfigureGroup", { group })}>
              <HugeiconsIcon icon={Settings01Icon} data-icon="inline-start" aria-hidden="true" />
              {t("reuseActivityConfigure")}
            </Link>
          </li>
        })}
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
