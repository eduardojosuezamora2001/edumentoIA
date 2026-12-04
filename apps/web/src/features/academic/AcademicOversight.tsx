import { useDeferredValue, useId, useState, type ReactNode } from "react"
import { useQuery } from "@tanstack/react-query"
import { Link, useParams, useSearchParams } from "react-router-dom"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { FilterLayout } from "../../components/FilterLayout"
import { PageHeading } from "../../components/WorkspaceUI"
import { useAuth } from "../auth/provider"
import { api } from "../institutional/api"
import { WeeklySchedule } from "./WeeklySchedule"

const entry = z.object({ id: z.guid(), name: z.string() })
const student = entry.extend({ center: z.string() })
const classroom = entry.extend({ code: z.string() })
const staff = entry.extend({ email: z.string().nullable() })
const assignment = classroom.extend({
  institution_id: z.guid(), center: z.string(), status: z.string(), started_at: z.string(),
  ended_at: z.string().nullable(),
})
const studentDetail = student.extend({
  institution_id: z.guid(), status: z.string(), created_at: z.string(), classrooms: z.array(assignment),
  attendance: z.array(z.object({ group_id: z.guid(), occurs_on: z.string(), label: z.string(), status: z.string() })),
  grades: z.array(z.object({ group_id: z.guid(), title: z.string(), points: z.string(), max_points: z.string() })),
})
const staffDetail = staff.extend({
  classrooms: z.array(assignment),
  roles: z.array(z.object({ institution_id: z.guid().nullable(), center: z.string(), role: z.string(), status: z.string() })),
})
const pageSizes = [10, 20, 30, 50, 100]
const sections = ["centers", "students", "teachers", "employees"] as const
const linkStyle = "w-fit underline underline-offset-4"

function SearchDirectory<T extends { id: string; name: string }>({ path, token, schema, title, label, minLength = 0, extraFilters, renderRow }: {
  path: string; token: string; schema: z.ZodType<T>; title: string; label: string
  minLength?: number; extraFilters?: ReactNode; renderRow: (item: T) => ReactNode
}) {
  const { t } = useTranslation("common")
  const inputId = useId()
  const [search, setSearch] = useState("")
  const [limit, setLimit] = useState(30)
  const [page, setPage] = useState(1)
  const offset = (page - 1) * limit
  const term = useDeferredValue(search.trim())
  const valid = term.length >= minLength
  const query = useQuery({
    queryKey: ["academic-oversight", token, path, term, offset, limit],
    queryFn: ({ signal }) => {
      const [endpoint, filters] = path.split("?")
      const query = new URLSearchParams(filters)
      query.set("search", term)
      query.set("offset", String(offset))
      query.set("limit", String(limit + 1))
      return api(`${endpoint}?${query}`, token, z.array(schema), { signal })
    },
    enabled: valid,
    retry: false,
  })
  return <FilterLayout
    title={title}
    headingAs="h2"
    filterKey={JSON.stringify([path, term])}
    limit={limit}
    pageSizes={pageSizes}
    onLimitChange={value => { setLimit(value); setPage(1) }}
    page={page}
    hasPrevious={page > 1}
    hasNext={!!query.data && query.data.length > limit && offset + limit <= 10000}
    previous={() => setPage(page - 1)}
    next={() => setPage(page + 1)}
    loading={valid && query.isFetching}
    filters={<FieldGroup className="rounded-lg border bg-card p-4">
      <Field className="max-w-md">
        <FieldLabel htmlFor={inputId}>{label}</FieldLabel>
        <Input id={inputId} type="search" maxLength={100} value={search} onChange={event => {
          setSearch(event.target.value)
          setPage(1)
        }} />
      </Field>
      {extraFilters}
    </FieldGroup>}
    results={!valid ? <p className="p-4 text-muted-foreground">{t("oversightSearchHelp")}</p>
      : query.isPending ? <p className="p-4" role="status">{t("loading")}</p>
      : query.isError ? <div className="flex flex-wrap items-center gap-3 p-4">
        <p role="alert">{t("requestError")}</p>
        <Button variant="outline" type="button" onClick={() => void query.refetch()}>{t("retry")}</Button>
      </div>
      : query.data.length ? <ul className="divide-y bg-card">
        {query.data.slice(0, limit).map(item => <li key={item.id} className="p-3">{renderRow(item)}</li>)}
      </ul> : <p className="p-4" role="status">{t("oversightNoResults")}</p>}
  />
}

function PersonDetail({ path, base, token, type }: {
  path: string; base: string; token: string; type: "student" | "staff"
}) {
  const { t, i18n } = useTranslation("common")
  const query = useQuery({
    queryKey: ["academic-oversight-person", token, path, type],
    queryFn: ({ signal }) => api(path, token, z.union([studentDetail, staffDetail]), { signal }),
    retry: false,
  })
  if (query.isPending) return <p role="status">{t("loading")}</p>
  if (query.isError) return <p role="alert">{t("requestError")}</p>
  const data = query.data
  const date = (value: string) => new Intl.DateTimeFormat(i18n.language, { dateStyle: "medium", timeZone: "UTC" }).format(new Date(value))
  const groupNames = new Map(data.classrooms.map(room => [room.id, room.code]))
  return <div className="grid gap-4 border-t pt-3 text-sm">
    {"attendance" in data ? <>
      <Link className={linkStyle} to={`/institutions/${data.institution_id}`}>{data.center}</Link>
      <p>{t(`oversightStatus.${data.status}`, { defaultValue: data.status })} · {t("oversightRegistered", { date: date(data.created_at) })}</p>
    </> : <>
      {data.email && <p>{data.email}</p>}
      <ul className="grid gap-1">{data.roles.map(role => <li key={`${role.institution_id ?? role.center}-${role.role}`}>
        {t(`oversightRole.${role.role}`, { defaultValue: role.role })} · {role.institution_id
          ? <Link className={linkStyle} to={`/institutions/${role.institution_id}`}>{role.center}</Link>
          : role.center}
      </li>)}</ul>
    </>}
    <div className="grid gap-1">
      <h3 className="font-semibold">{t("academic:classroomsTab")}</h3>
      {data.classrooms.length === 0 ? <p>{t("oversightNoResults")}</p> : <ul className="grid gap-1">{data.classrooms.map(room => <li key={room.id + room.started_at}>
        <Link className={linkStyle} to={`${base}?section=students&group=${room.id}&center=${room.institution_id}`}>{room.name} · {room.code}</Link>
        {" · "}{room.center} · {t(`oversightStatus.${room.status}`, { defaultValue: room.status })}
        {" · "}{date(room.started_at)}{room.ended_at ? " – " + date(room.ended_at) : ""}
      </li>)}</ul>}
    </div>
    {"attendance" in data && <>
      <div className="grid gap-1">
        <h3 className="font-semibold">{t("oversightAttendance")}</h3>
        {data.attendance.length === 0 ? <p>{t("oversightNoResults")}</p> : <ul className="grid gap-1">{data.attendance.map((item, index) => <li key={index}>
          {date(item.occurs_on)} · {groupNames.get(item.group_id)} · {item.label} · {t(`oversightStatus.${item.status}`)}
        </li>)}</ul>}
      </div>
      <div className="grid gap-1">
        <h3 className="font-semibold">{t("oversightGrades")}</h3>
        {data.grades.length === 0 ? <p>{t("oversightNoResults")}</p> : <ul className="grid gap-1">{data.grades.map((item, index) => <li key={index}>
          {groupNames.get(item.group_id)} · {item.title} · {item.points} / {item.max_points}
        </li>)}</ul>}
      </div>
    </>}
  </div>
}

function PersonRow({ name, subtitle, path, base, token, type }: {
  name: string; subtitle?: string | null; path: string; base: string; token: string; type: "student" | "staff"
}) {
  const [open, setOpen] = useState(false)
  return <details className="grid gap-2" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer py-1 font-medium">{name}{subtitle && <span className="ml-2 text-sm font-normal text-muted-foreground">{subtitle}</span>}</summary>
    {open && <PersonDetail path={path} base={base} token={token} type={type} />}
  </details>
}

export function AcademicOversight() {
  const { organizationId = "" } = useParams()
  const { t } = useTranslation("common")
  const { session } = useAuth()
  const token = session?.user.id ?? ""
  const [selected, setSelected] = useState<z.infer<typeof entry>>()
  const [parameters, setParameters] = useSearchParams()
  const section = sections.find(value => value === parameters.get("section")) ?? "centers"
  const filters = new URLSearchParams()
  for (const name of ["center", "group"] as const) {
    const parsed = z.guid().safeParse(parameters.get(name))
    if (parsed.success) filters.set(name === "center" ? "institution_id" : "group_id", parsed.data)
  }
  if (!z.guid().safeParse(organizationId).success || !token) return <p role="alert">{t("invalidId")}</p>
  const path = `/organizations/${organizationId}/academic-oversight`
  return <section className="grid gap-4">
    <Link className="w-fit text-sm underline" to={`/organizations/${organizationId}`}>{t("organizations")}</Link>
    <PageHeading title={t("academicOversight")} />
    <Tabs value={section} onValueChange={value => setParameters({ section: value })} className="min-w-0">
      <TabsList variant="line" aria-label={t("academicOversight")}>
        <TabsTrigger value="centers">{t("institutions")}</TabsTrigger>
        <TabsTrigger value="students">{t("students:title")}</TabsTrigger>
        <TabsTrigger value="teachers">{t("oversightSection.teachers")}</TabsTrigger>
        <TabsTrigger value="employees">{t("oversightSection.employees")}</TabsTrigger>
      </TabsList>
      <TabsContent value="centers">
        {selected ? <section key={selected.id} className="grid gap-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-lg font-semibold">{selected.name}</h2>
            <Link className={linkStyle} to={`${path}?section=students&center=${selected.id}`}>{t("students:title")}</Link>
            <Button variant="outline" onClick={() => setSelected(undefined)}>{t("oversightChooseCenter")}</Button>
          </div>
          <Tabs defaultValue="classrooms" className="min-w-0">
            <TabsList variant="line" aria-label={selected.name}>
              <TabsTrigger value="classrooms">{t("academic:classroomsTab")}</TabsTrigger>
              <TabsTrigger value="schedule">{t("academic:scheduleTitle")}</TabsTrigger>
            </TabsList>
            <TabsContent value="classrooms">
              <SearchDirectory token={token} path={`${path}/centers/${selected.id}/classrooms`} schema={classroom}
                title={t("academic:classroomsTab")} label={t("directorySearch")} renderRow={item => <Link className={linkStyle}
                  to={`${path}?section=students&center=${selected.id}&group=${item.id}`}>{item.name} · {item.code}</Link>} />
            </TabsContent>
            <TabsContent value="schedule"><WeeklySchedule institution={selected.id} token={token} oversight={organizationId} /></TabsContent>
          </Tabs>
        </section> : <SearchDirectory token={token} path={path + "/centers"} schema={entry} title={t("institutions")} label={t("oversightSearchCenter")}
          renderRow={item => <Button variant="ghost" type="button" onClick={() => setSelected(item)}>{item.name}</Button>} />}
      </TabsContent>
      <TabsContent value="students">
        <SearchDirectory key={filters.toString()} token={token} path={`${path}/students?${filters}`} schema={student}
          title={t("students:title")} label={t("oversightSearchStudent")} minLength={filters.size ? 0 : 2}
          extraFilters={filters.size > 0 && <div className="flex flex-wrap items-center gap-3">
            <span>{t(filters.has("group_id") ? "oversightFilteredClassroom" : "oversightFilteredCenter")}</span>
            <Link className={linkStyle} to={path + "?section=students"}>{t("oversightClearFilter")}</Link>
          </div>}
          renderRow={item => <PersonRow name={item.name} subtitle={item.center} path={`${path}/students/${item.id}`} base={path} token={token} type="student" />} />
      </TabsContent>
      {(["teachers", "employees"] as const).map(kind => <TabsContent key={kind} value={kind}>
        <SearchDirectory token={token} path={`${path}/staff/${kind}`} schema={staff}
          title={t(`oversightSection.${kind}`)} label={t(`oversightSearchStaff.${kind}`)}
          renderRow={item => <PersonRow name={item.name} subtitle={item.email} path={`${path}/staff/${kind}/${item.id}`} base={path} token={token} type="staff" />} />
      </TabsContent>)}
    </Tabs>
  </section>
}
