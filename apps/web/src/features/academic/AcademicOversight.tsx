import { useDeferredValue, useId, useState, type ReactNode } from "react"
import { useQuery } from "@tanstack/react-query"
import { Link, useParams, useSearchParams } from "react-router-dom"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { Input } from "@workspace/ui/components/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { FilterHeading, FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { PageHeading } from "../../components/WorkspaceUI"
import { useAuth } from "../auth/provider"
import { api } from "../../services/http"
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
const sections = ["centers", "students", "employees"] as const
const linkStyle = "w-fit underline underline-offset-4"

function SearchDirectory<T extends { id: string; name: string }>({ path, token, schema, title, label, minLength = 0, extraFilters, renderRow }: {
  path: string; token: string; schema: z.ZodType<T>; title: string; label: string
  minLength?: number; extraFilters?: ReactNode; renderRow: (item: T) => ReactNode
}) {
  const { t } = useTranslation("common")
  const inputId = useId()
  const [search, setSearch] = useState("")
  const [limit, setLimit] = useState(30)
  const [pagination, setPagination] = useState({ path, page: 1 })
  const page = pagination.path === path ? pagination.page : 1
  const setPage = (page: number) => setPagination({ path, page })
  const offset = (page - 1) * limit
  const term = useDeferredValue(search.trim())
  const valid = term.length >= minLength
  const query = useQuery({
    queryKey: ["academic-oversight", token, path, term, offset, limit],
    queryFn: async ({ signal }) => {
      const [endpoint, filters] = path.split("?")
      const query = new URLSearchParams(filters)
      query.set("search", term)
      query.set("offset", String(offset))
      query.set("limit", String(limit + 1))
      let total: number | undefined
      const items = await api(`${endpoint}?${query}`, token, z.array(schema), { signal }, headers => {
        const count = headers.get("X-Total-Count")
        if (count !== null && /^\d+$/.test(count)) total = Number(count)
      })
      return { items, total }
    },
    enabled: valid,
    retry: false,
  })
  return <FilterLayout>
    <FilterHeading title={title} headingAs="h2" />
    <FieldGroup className="rounded-lg border bg-card p-4 sm:flex-row sm:flex-wrap">
      <Field className="max-w-md">
        <FieldLabel htmlFor={inputId}>{label}</FieldLabel>
        <Input id={inputId} type="search" maxLength={100} value={search} onChange={event => {
          setSearch(event.target.value)
          setPage(1)
        }} />
      </Field>
      {extraFilters}
    </FieldGroup>
    <FilterPanel>
      <FilterResults filterKey={JSON.stringify([path, term])} limit={limit} page={page} loading={valid && query.isFetching}>
        {!valid ? <p className="p-4 text-muted-foreground">{t("oversightSearchHelp")}</p>
          : query.isPending ? <p className="p-4" role="status">{t("loading")}</p>
          : query.isError ? <div className="flex flex-wrap items-center gap-3 p-4">
            <p role="alert">{t("requestError")}</p>
            <Button variant="outline" type="button" onClick={() => void query.refetch()}>{t("retry")}</Button>
          </div>
          : query.data.items.length ? <ul className="divide-y bg-card">
            {query.data.items.slice(0, limit).map(item => <li key={item.id} className="p-3">{renderRow(item)}</li>)}
          </ul> : <p className="p-4" role="status">{t("oversightNoResults")}</p>}
      </FilterResults>
      <FilterPagination
        limit={limit}
        pageSizes={pageSizes}
        page={page}
        totalPages={query.data?.total === undefined ? undefined : Math.max(1, Math.ceil(query.data.total / limit))}
        loading={valid && query.isFetching}
        onLimitChange={value => { setLimit(value); setPage(1) }}
        hasPrevious={page > 1}
        hasNext={!!query.data && query.data.length > limit && offset + limit <= 10000}
        previous={() => setPage(page - 1)}
        next={() => setPage(page + 1)}
      />
    </FilterPanel>
  </FilterLayout>
}

function PersonDetail({ path, base, token, type, onNavigate }: {
  path: string; base: string; token: string; type: "student" | "staff"; onNavigate?: () => void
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
  const classrooms = (<div className="grid gap-1">
      <h3 className="font-semibold">{t("academic:classroomsTab")}</h3>
      {data.classrooms.length === 0 ? <p>{t("oversightNoResults")}</p> : <ul className="grid gap-1">{data.classrooms.map(room => <li key={room.id + room.started_at}>
        <Link onClick={onNavigate} className={linkStyle} to={`${base}?section=students&group=${room.id}&center=${room.institution_id}`}>{room.name} · {room.code}</Link>
        {" · "}{room.center} · {t(`oversightStatus.${room.status}`, { defaultValue: room.status })}
        {" · "}{date(room.started_at)}{room.ended_at ? " – " + date(room.ended_at) : ""}
      </li>)}</ul>}
    </div>)
  if ("attendance" in data) {
    return (
      <Tabs defaultValue="overview" className="min-w-0">
        <TabsList variant="line" className="h-auto max-w-full flex-wrap justify-start" aria-label={t("students:title")}>
          <TabsTrigger value="overview">{t("overview")}</TabsTrigger>
          <TabsTrigger value="classrooms">{t("academic:classroomsTab")}</TabsTrigger>
          <TabsTrigger value="attendance">{t("oversightAttendance")}</TabsTrigger>
          <TabsTrigger value="grades">{t("oversightGrades")}</TabsTrigger>
        </TabsList>
        <TabsContent value="overview" className="grid gap-2 rounded-lg border p-4">
          <Link onClick={onNavigate} className={linkStyle} to={`/institutions/${data.institution_id}`}>{data.center}</Link>
          <p>{t(`oversightStatus.${data.status}`, { defaultValue: data.status })} · {t("oversightRegistered", { date: date(data.created_at) })}</p>
        </TabsContent>
        <TabsContent value="classrooms" className="rounded-lg border p-4">{classrooms}</TabsContent>
        <TabsContent value="attendance" className="rounded-lg border p-4">
          <div className="grid gap-1">
            <h3 className="font-semibold">{t("oversightAttendance")}</h3>
            {data.attendance.length === 0 ? <p>{t("oversightNoResults")}</p> : <ul className="grid gap-1">{data.attendance.map((item, index) => <li key={index}>
              {date(item.occurs_on)} · {groupNames.get(item.group_id)} · {item.label} · {t(`oversightStatus.${item.status}`)}
            </li>)}</ul>}
          </div>
        </TabsContent>
        <TabsContent value="grades" className="rounded-lg border p-4">
          <div className="grid gap-1">
            <h3 className="font-semibold">{t("oversightGrades")}</h3>
            {data.grades.length === 0 ? <p>{t("oversightNoResults")}</p> : <ul className="grid gap-1">{data.grades.map((item, index) => <li key={index}>
              {groupNames.get(item.group_id)} · {item.title} · {item.points} / {item.max_points}
            </li>)}</ul>}
          </div>
        </TabsContent>
      </Tabs>
    )
  }
  return (
    <Tabs defaultValue="overview" className="min-w-0">
      <TabsList variant="line" className="h-auto max-w-full flex-wrap justify-start" aria-label={t("oversightSection.employees")}>
        <TabsTrigger value="overview">{t("overview")}</TabsTrigger>
        <TabsTrigger value="roles">{t("oversightStaffRoles")}</TabsTrigger>
        <TabsTrigger value="classrooms">{t("academic:classroomsTab")}</TabsTrigger>
      </TabsList>
      <TabsContent value="overview" className="rounded-lg border p-4">{data.email ?? t("oversightNoResults")}</TabsContent>
      <TabsContent value="roles" className="rounded-lg border p-4">
        <ul className="grid gap-1">{data.roles.map(role => <li key={`${role.institution_id ?? role.center}-${role.role}`}>
          {t(`oversightRole.${role.role}`, { defaultValue: role.role })} · {role.institution_id
            ? <Link onClick={onNavigate} className={linkStyle} to={`/institutions/${role.institution_id}`}>{role.center}</Link>
            : role.center}
        </li>)}</ul>
      </TabsContent>
      <TabsContent value="classrooms" className="rounded-lg border p-4">{classrooms}</TabsContent>
    </Tabs>
  )
}

function PersonProfileDialog({ name, subtitle, path, base, token, type }: {
  name: string; subtitle: string | null; path: string; base: string; token: string; type: "student" | "staff"
}) {
  const [open, setOpen] = useState(false)
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger render={<Button variant="ghost" className="h-auto w-full flex-wrap justify-start whitespace-normal text-left" />}>
        <span className="font-medium">{name}</span>
        {subtitle && <span className="text-sm font-normal text-muted-foreground">{subtitle}</span>}
      </DialogTrigger>
      <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-3xl">
        <DialogHeader>
          <DialogTitle>{name}</DialogTitle>
          {subtitle && <DialogDescription>{subtitle}</DialogDescription>}
        </DialogHeader>
        {open && <PersonDetail path={path} base={base} token={token} type={type} onNavigate={() => setOpen(false)} />}
      </DialogContent>
    </Dialog>
  )
}

export function AcademicOversight() {
  const { organizationId = "" } = useParams()
  const { t } = useTranslation("common")
  const { session } = useAuth()
  const token = session?.user.id ?? ""
  const [selected, setSelected] = useState<z.infer<typeof entry>>()
  const [parameters, setParameters] = useSearchParams()
  const requestedSection = parameters.get("section")
  const section = requestedSection === "teachers" ? "employees" : sections.find(value => value === requestedSection) ?? "centers"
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
          renderRow={item => <PersonProfileDialog type="student" name={item.name} subtitle={item.center} path={`${path}/students/${item.id}`} base={path} token={token} />} />
      </TabsContent>
      <TabsContent value="employees"><StaffDirectory path={path} token={token} /></TabsContent>
    </Tabs>
  </section>
}

function StaffDirectory({ path, token }: { path: string; token: string }) {
  const { t } = useTranslation("common")
  const id = useId()
  const [parameters, setParameters] = useSearchParams()
  const selected = parameters.get("category")
  const legacyTeachers = parameters.get("section") === "teachers" || parameters.get("staff") === "teachers"
  const category = selected === "teacher" || selected === "director" ? selected : legacyTeachers ? "teacher" : ""
  const parsed = z.guid().safeParse(parameters.get("institution_id"))
  const institution = parsed.success ? parsed.data : ""
  const centers = useQuery({
    queryKey: ["oversight-institution-options", token, path],
    queryFn: async ({ signal }) => {
      const institutions: z.infer<typeof entry>[] = []
      const limit = 100
      for (let offset = 0; offset <= 10000; offset += limit) {
        const query = new URLSearchParams({ offset: String(offset), limit: String(limit) })
        const batch = await api(path + "/centers?" + query, token, z.array(entry), { signal })
        institutions.push(...batch)
        if (batch.length < limit) break
      }
      return institutions
    },
  })
  const filters = new URLSearchParams()
  if (category) filters.set("category", category)
  if (institution) filters.set("institution_id", institution)

  function changeFilter(nextCategory: string, nextInstitution: string) {
    const next = new URLSearchParams({ section: "employees" })
    if (nextCategory) next.set("category", nextCategory)
    if (nextInstitution) next.set("institution_id", nextInstitution)
    setParameters(next)
  }

  return (
    <SearchDirectory token={token} path={path + "/staff/employees?" + filters} schema={staff}
      title={t("oversightSection.employees")} label={t("oversightSearchStaff.employees")}
      extraFilters={<>
        <Field className="sm:w-auto">
          <FieldLabel htmlFor={id + "-category"}>{t("oversightStaffCategory")}</FieldLabel>
          <NativeSelect id={id + "-category"} value={category} onChange={event => changeFilter(event.target.value, institution)}>
            <NativeSelectOption value="">{t("workspaceAll")}</NativeSelectOption>
            <NativeSelectOption value="teacher">{t("oversightRole.teacher")}</NativeSelectOption>
            <NativeSelectOption value="director">{t("oversightRole.director")}</NativeSelectOption>
          </NativeSelect>
        </Field>
        <Field className="sm:max-w-xs">
          <FieldLabel htmlFor={id + "-institution"}>{t("institution")}</FieldLabel>
          <NativeSelect id={id + "-institution"} className="w-full" value={institution}
            onChange={event => changeFilter(category, event.target.value)}>
            <NativeSelectOption value="">{t("oversightAllInstitutions")}</NativeSelectOption>
            {institution && !centers.data?.some(center => center.id === institution) &&
              <NativeSelectOption value={institution}>{t(centers.isPending ? "loading" : "oversightNoResults")}</NativeSelectOption>}
            {centers.data?.map(center => <NativeSelectOption key={center.id} value={center.id}>{center.name}</NativeSelectOption>)}
          </NativeSelect>
          {centers.isPending && <p role="status" className="text-sm text-muted-foreground">{t("loading")}</p>}
          {centers.isError && <Button type="button" variant="outline" size="sm" onClick={() => void centers.refetch()}>{t("retry")}</Button>}
        </Field>
      </>}
      renderRow={item => <PersonProfileDialog type="staff" name={item.name} subtitle={item.email}
        path={path + "/staff/employees/" + item.id} base={path} token={token} />} />
  )
}
