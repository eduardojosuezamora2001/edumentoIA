import { useDeferredValue, useId, useState, type ReactNode } from "react"
import { useQuery } from "@tanstack/react-query"
import { Link, useParams, useSearchParams } from "react-router-dom"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { Input } from "@workspace/ui/components/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { FilterHeading, FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { PageHeading } from "../../components/WorkspaceUI"
import { useAuth } from "../auth/provider"
import { api } from "../../services/http"
import { WeeklySchedule } from "./WeeklySchedule"
import { StaffMobilityForm } from "./StaffMobilityForm"
import { centerDetailsSchema, InstitutionDetails } from "../institutional/InstitutionLocation"
import { TeacherClassifications } from "./TeacherClassifications"
import { TeacherAreas } from "./TeacherAreas"
import { OversightInstitutionCatalog } from "./OversightInstitutionCatalog"

const entry = z.object({ id: z.guid(), name: z.string() })
const student = entry.extend({ center: z.string() })
const classroom = entry.extend({ code: z.string() })
const staff = entry.extend({ email: z.string().nullable() })
const teacherAccount = z.object({
  id: z.guid(), profile_id: z.guid().nullable(), name: z.string(), login_email: z.string().nullable(), role: z.string(),
  activation_status: z.enum(["pending_email", "email_sent", "email_failed", "activated"]),
  institution_id: z.guid().nullable(), institution_name: z.string().nullable(),
})
const assignment = classroom.extend({
  institution_id: z.guid(), center: z.string(), status: z.string(), started_at: z.string(),
  ended_at: z.string().nullable(),
})
const studentDetail = student.extend({
  current_sections: z.array(z.string()),
  institution_id: z.guid(), status: z.string(), created_at: z.string(), classrooms: z.array(assignment),
  attendance: z.array(z.object({ group_id: z.guid(), occurs_on: z.string(), label: z.string(), status: z.string() })),
  grades: z.array(z.object({ group_id: z.guid(), title: z.string(), points: z.string(), max_points: z.string() })),
})
const staffRole = z.object({ institution_id: z.guid().nullable(), center: z.string(), role: z.string(), status: z.string() })
const staffDetail = staff.extend({
  can_manage_assignments: z.boolean().default(false),
  classrooms: z.array(assignment),
  roles: z.array(staffRole),
  history: z.array(staffRole.extend({ started_at: z.string().nullable(), ended_at: z.string().nullable() })),
})
const pageSizes = [10, 20, 30, 50, 100]
const sections = ["centers", "students", "employees"] as const
const linkStyle = "w-fit underline underline-offset-4"

function SearchDirectory<T extends { id: string; name: string }>({ path, token, schema, title, label, minLength = 0, extraFilters, renderRow, renderItems }: {
  path: string; token: string; schema: z.ZodType<T>; title: string; label: string
  minLength?: number; extraFilters?: ReactNode; renderRow?: (item: T) => ReactNode; renderItems?: (items: T[]) => ReactNode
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
          : query.data.items.length ? (renderItems ? renderItems(query.data.items.slice(0, limit)) : <ul className="divide-y bg-card">
            {query.data.items.slice(0, limit).map(item => <li key={item.id} className="p-3">{renderRow?.(item)}</li>)}
          </ul>) : <p className="p-4" role="status">{t("oversightNoResults")}</p>}
      </FilterResults>
      <FilterPagination
        limit={limit}
        pageSizes={pageSizes}
        page={page}
        totalPages={query.data?.total === undefined ? undefined : Math.max(1, Math.ceil(query.data.total / limit))}
        loading={valid && query.isFetching}
        onLimitChange={value => { setLimit(value); setPage(1) }}
        hasPrevious={page > 1}
        hasNext={(query.data?.items.length ?? 0) > limit && offset + limit <= 10000}
        previous={() => setPage(page - 1)}
        next={() => setPage(page + 1)}
      />
    </FilterPanel>
  </FilterLayout>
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
  const classrooms = (<div className="grid gap-1">
      <h3 className="font-semibold">{t("academic:classroomsTab")}</h3>
      {data.classrooms.length === 0 ? <p>{t("oversightNoResults")}</p> : <ul className="grid gap-1">{data.classrooms.map(room => <li key={room.id + room.started_at}>
        <Link className={linkStyle} to={`${base}?section=students&group=${room.id}&center=${room.institution_id}`}>{room.name} · {room.code}</Link>
        {" · "}{room.center} · {t(`oversightStatus.${room.status}`, { defaultValue: room.status })}
        {" · "}{date(room.started_at)}{room.ended_at ? " – " + date(room.ended_at) : ""}
      </li>)}</ul>}
    </div>)
  if ("attendance" in data) {
    return (
      <>
        <PageHeading title={data.name} description={<>
          <Link className={linkStyle} to={`/institutions/${data.institution_id}`}>{data.center}</Link>
          <span className="ml-3">{data.current_sections.length
            ? `${t("academic:sections")}: ${data.current_sections.join(", ")}`
            : t("oversightNoSection")}</span>
        </>} />
        <Tabs defaultValue="classrooms" className="min-w-0">
        <TabsList variant="line" className="h-auto max-w-full flex-wrap justify-start" aria-label={t("students:title")}>
          <TabsTrigger value="classrooms">{t("academic:classroomsTab")}</TabsTrigger>
          <TabsTrigger value="attendance">{t("oversightAttendance")}</TabsTrigger>
          <TabsTrigger value="grades">{t("oversightGrades")}</TabsTrigger>
        </TabsList>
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
      </Tabs></>
    )
  }
  const canClassify = data.can_manage_assignments && data.roles.some(role => role.role === "teacher")
  return (
    <><PageHeading title={data.name} description={data.email} /><Tabs defaultValue="institutions" className="min-w-0">
      <TabsList variant="line" className="h-auto max-w-full flex-wrap justify-start" aria-label={t("oversightSection.employees")}>
        <TabsTrigger value="institutions">{t("institutions")}</TabsTrigger>
        <TabsTrigger value="history">{t("oversightEmploymentHistory")}</TabsTrigger>
        <TabsTrigger value="roles">{t("oversightStaffRoles")}</TabsTrigger>
        {canClassify && <TabsTrigger value="classifications">{t("teacherClassifications.title")}</TabsTrigger>}
        {canClassify && <TabsTrigger value="areas">{t("teacherAreas.title")}</TabsTrigger>}
        <TabsTrigger value="classrooms">{t("academic:classroomsTab")}</TabsTrigger>
      </TabsList>
      {canClassify && <TabsContent value="classifications" className="rounded-lg border p-4">
        <TeacherClassifications path={`${base}/staff/employees/${data.id}/classifications`} token={token} />
      </TabsContent>}
      {canClassify && <TabsContent value="areas" className="rounded-lg border p-4">
        <TeacherAreas path={`${base}/staff/employees/${data.id}/areas`} token={token} />
      </TabsContent>}
      <TabsContent value="institutions" className="rounded-lg border p-4">
        {data.roles.some(role => role.institution_id) ? <ul className="grid gap-2">
          {[...new Map(data.roles.flatMap(role => role.institution_id ? [[role.institution_id, role.center] as const] : [])).entries()]
            .map(([id, name]) => <li key={id}><Link className={linkStyle} to={`${base}/centers/${id}`}>{name}</Link></li>)}
        </ul> : <p>{t("oversightUnassigned")}</p>}
        {data.can_manage_assignments && <StaffMobilityForm base={base} token={token} profileId={data.id} email={data.email} roles={data.roles} />}
      </TabsContent>
      <TabsContent value="history" className="overflow-x-auto rounded-lg border">
        {data.history.length ? <table className="w-full text-left text-sm">
          <thead className="border-b bg-muted"><tr>
            {[t("institution"), t("oversightStaffRoles"), t("oversightHistoryStart"), t("oversightHistoryEnd")].map(label =>
              <th key={label} scope="col" className="px-4 py-3">{label}</th>)}
          </tr></thead>
          <tbody className="divide-y">{data.history.map((item, index) => <tr key={index}>
            <td className="px-4 py-3">{item.center}</td>
            <td className="px-4 py-3">{t(`oversightRole.${item.role}`, { defaultValue: item.role })}</td>
            <td className="px-4 py-3">{item.started_at ? date(item.started_at) : t("oversightDateUnavailable")}</td>
            <td className="px-4 py-3">{item.ended_at ? date(item.ended_at)
              : t(item.status === "active" ? "oversightStatus.active" : "oversightDateUnavailable")}</td>
          </tr>)}</tbody>
        </table> : <p className="p-4">{t("oversightNoResults")}</p>}
      </TabsContent>
      <TabsContent value="roles" className="rounded-lg border p-4">
        <ul className="grid gap-1">{data.roles.map(role => <li key={`${role.institution_id ?? role.center}-${role.role}`}>
          {t(`oversightRole.${role.role}`, { defaultValue: role.role })} · {role.institution_id
            ? <Link className={linkStyle} to={`/institutions/${role.institution_id}`}>{role.center}</Link>
            : role.center}
          {role.status === "unassigned" && <> · {t("oversightStatus.unassigned")}</>}
        </li>)}</ul>
      </TabsContent>
      <TabsContent value="classrooms" className="rounded-lg border p-4">{classrooms}</TabsContent>
    </Tabs></>
  )
}

function PersonProfileLink({ name, subtitle, path }: {
  name: string; subtitle: string | null; path: string
}) {
  return <Link to={path} target="_blank" rel="noopener noreferrer"
    className="flex flex-wrap items-baseline gap-x-2 rounded-md px-3 py-2 hover:bg-accent focus-visible:outline focus-visible:outline-ring">
    <span className="font-medium">{name}</span>
    {subtitle && <span className="text-sm text-muted-foreground">{subtitle}</span>}
  </Link>
}

export function AcademicOversight() {
  const { organizationId = "", profileId, personType } = useParams()
  const { t } = useTranslation("common")
  const { session } = useAuth()
  const token = session?.user.id ?? ""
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
  if (personType === "centers" && profileId && z.guid().safeParse(profileId).success) {
    return <OversightCenter path={path} id={profileId} token={token} organizationId={organizationId} />
  }
  if (profileId) {
    if (!z.guid().safeParse(profileId).success || (personType !== "students" && personType !== "employees")) {
      return <p role="alert">{t("invalidId")}</p>
    }
    const isStudent = personType === "students"
    return <section className="grid gap-4">
      <Link className={linkStyle} to={`${path}?section=${personType}`}>
        {t(isStudent ? "students:title" : "oversightSection.employees")}
      </Link>
      <PersonDetail path={`${path}/${isStudent ? "students" : "staff/employees"}/${profileId}`}
        base={path} token={token} type={isStudent ? "student" : "staff"} />
    </section>
  }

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
        <SearchDirectory token={token} path={path + "/centers"} schema={entry}
          title={t("institutions")} label={t("oversightSearchCenter")}
          renderRow={item => <PersonProfileLink name={item.name} subtitle={null} path={`${path}/centers/${item.id}`} />} />
      </TabsContent>
      <TabsContent value="students">
        <SearchDirectory key={filters.toString()} token={token} path={`${path}/students?${filters}`} schema={student}
          title={t("students:title")} label={t("oversightSearchStudent")} minLength={filters.size ? 0 : 2}
          extraFilters={filters.size > 0 && <div className="flex flex-wrap items-center gap-3">
            <span>{t(filters.has("group_id") ? "oversightFilteredClassroom" : "oversightFilteredCenter")}</span>
            <Link className={linkStyle} to={path + "?section=students"}>{t("oversightClearFilter")}</Link>
          </div>}
          renderRow={item => <PersonProfileLink name={item.name} subtitle={item.center} path={`${path}/students/${item.id}`} />} />
      </TabsContent>
      <TabsContent value="employees"><StaffDirectory path={path} token={token} /></TabsContent>
    </Tabs>
  </section>
}

function StaffDirectory({ path, token }: { path: string; token: string }) {
  const { t } = useTranslation("common")
  const id = useId()
  const [parameters, setParameters] = useSearchParams()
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
  const options = [
    { key: "category", label: t("oversightStaffCategory"), values: [
      ["teacher", t("oversightRole.teacher")], ["director", t("oversightRole.director")], ["administrative", t("staff")],
    ] },
    { key: "activation_status", label: t("oversightActivationStatus"), values: [
      ["activated", t("oversightAccountActivated")], ["pending", t("oversightAccountPending")],
      ["email_failed", t("oversightAccountEmailFailed")],
    ] },
    { key: "assignment_status", label: t("oversightAssignmentStatus"), values: [
      ["assigned", t("oversightAssigned")], ["unassigned", t("oversightUnassigned")],
    ] },
    { key: "institution_id", label: t("institution"), values: (centers.data ?? []).map(center => [center.id, center.name]) },
  ]
  const filters = new URLSearchParams()
  for (const { key, values } of options) {
    const value = parameters.get(key)
    if (value && (values.some(([id]) => id === value) || (key === "institution_id" && z.guid().safeParse(value).success))) {
      filters.set(key, value)
    }
  }
  if (!filters.has("category") && (parameters.get("section") === "teachers" || parameters.get("staff") === "teachers")) {
    filters.set("category", "teacher")
  }

  function changeFilter(key: string, value: string) {
    const next = new URLSearchParams(filters)
    next.set("section", "employees")
    if (value) next.set(key, value)
    else next.delete(key)
    if (key === "assignment_status" && value === "unassigned") next.delete("institution_id")
    if (key === "institution_id" && value && next.get("assignment_status") === "unassigned") next.delete("assignment_status")
    setParameters(next)
  }

  return <SearchDirectory token={token} path={path + "/teacher-accounts?" + filters} schema={teacherAccount}
    title={t("oversightSection.employees")} label={t("oversightSearchStaff.employees")}
    extraFilters={options.map(({ key, label, values }) => {
      const value = filters.get(key) ?? ""
      return <Field key={key} className="sm:w-auto sm:max-w-xs">
        <FieldLabel htmlFor={id + key}>{label}</FieldLabel>
        <NativeSelect id={id + key} value={value} onChange={event => changeFilter(key, event.target.value)}>
          <NativeSelectOption value="">{t(key === "institution_id" ? "oversightAllInstitutions" : "workspaceAll")}</NativeSelectOption>
          {value && !values.some(([option]) => option === value) &&
            <NativeSelectOption value={value}>{t(centers.isPending ? "loading" : "oversightNoResults")}</NativeSelectOption>}
          {values.map(([option, name]) => <NativeSelectOption key={option} value={option}>{name}</NativeSelectOption>)}
        </NativeSelect>
        {key === "institution_id" && centers.isError &&
          <Button variant="outline" size="sm" onClick={() => void centers.refetch()}>{t("retry")}</Button>}
      </Field>
    })}
    renderItems={items => <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b bg-muted">
          <tr>{[t("oversightEmployeeName"), t("oversightEmployeeEmail"),
            t("oversightActivationStatus")].map(label => <th key={label} scope="col" className="px-4 py-3">{label}</th>)}</tr>
        </thead>
        <tbody className="divide-y bg-card">
          {items.map(item => <tr key={item.profile_id ?? item.id}>
            <td className="px-4 py-3 font-medium">{item.profile_id
              ? <Link target="_blank" rel="noopener noreferrer" className={linkStyle} to={`${path}/employees/${item.profile_id}`}>{item.name}</Link>
              : item.name}</td>
            <td className="px-4 py-3">{item.login_email ?? "?"}</td>
            <td className="px-4 py-3">{t(item.activation_status === "activated" ? "oversightAccountActivated"
              : item.activation_status === "email_failed" ? "oversightAccountEmailFailed" : "oversightAccountPending")}</td>
          </tr>)}
        </tbody>
      </table>
    </div>} />
}

function OversightCenter({ path, id, token, organizationId }: {
  path: string; id: string; token: string; organizationId: string
}) {
  const { t } = useTranslation("common")
  const base = `${path}/centers/${id}`
  const center = useQuery({
    queryKey: ["oversight-center", token, base],
    queryFn: ({ signal }) => api(base, token, centerDetailsSchema.extend({
      can_manage_catalog: z.boolean().default(false),
    }), { signal }),
  })
  if (center.isPending) return <p role="status">{t("loading")}</p>
  if (center.isError) return <p role="alert">{t("requestError")}</p>
  const tabs = [
    { value: "sections", label: t("academic:sections") },
    { value: "students", label: t("students:title") },
    { value: "administrative", label: t("staff") },
    { value: "teacher", label: t("oversightSection.teachers") },
    { value: "classrooms", label: t("academic:classroomsTab") },
    { value: "schedule", label: t("academic:scheduleTitle") },
    ...(center.data.can_manage_catalog ? [{ value: "catalog", label: t("academic:subjects") }] : []),
  ]
  return <section className="grid gap-4">
    <Link className={linkStyle} to={`${path}?section=centers`}>{t("institutions")}</Link>
    <PageHeading title={center.data.name} action={<Link className={linkStyle} to={`/institutions/${id}`}>{t("overview")}</Link>} />
    <InstitutionDetails center={center.data} />
    <Tabs defaultValue="sections">
      <TabsList variant="line" className="h-auto flex-wrap" aria-label={center.data.name}>
        {tabs.map(tab => <TabsTrigger key={tab.value} value={tab.value}>{tab.label}</TabsTrigger>)}
      </TabsList>
      <TabsContent value="students">
        <SearchDirectory token={token} path={`${path}/students?institution_id=${id}`} schema={student}
          title={t("students:title")} label={t("oversightSearchStudent")}
          renderRow={item => <PersonProfileLink name={item.name} subtitle={null} path={`${path}/students/${item.id}`} />} />
      </TabsContent>
      {(["administrative", "teacher"] as const).map(category => <TabsContent key={category} value={category}>
        <SearchDirectory token={token} path={`${path}/staff/${category === "teacher" ? "teachers" : "employees"}?institution_id=${id}&category=${category}`}
          schema={staff} title={category === "teacher" ? t("oversightSection.teachers") : t("staff")}
          label={t("oversightSearchStaff.employees")}
          renderRow={item => <PersonProfileLink name={item.name} subtitle={item.email} path={`${path}/employees/${item.id}`} />} />
      </TabsContent>)}
      <TabsContent value="sections">
        <SearchDirectory token={token} path={`${base}/sections`} schema={classroom}
          title={t("academic:sections")} label={t("directorySearch")}
          renderRow={item => {
            const name = item.name.trim()
            const code = item.code.trim()
            const nameIncludesCode = name.toLowerCase() === code.toLowerCase()
              || name.toLowerCase().endsWith(" " + code.toLowerCase())
            return <span>{!name ? code : code && !nameIncludesCode ? `${name} · ${code}` : name}</span>
          }} />
      </TabsContent>
      <TabsContent value="classrooms">
        <SearchDirectory token={token} path={`${base}/classrooms`} schema={classroom}
          title={t("academic:classroomsTab")} label={t("directorySearch")}
          renderRow={item => <Link className={linkStyle} to={`${path}?section=students&center=${id}&group=${item.id}`}>{item.name} · {item.code}</Link>} />
      </TabsContent>
      <TabsContent value="schedule"><WeeklySchedule institution={id} token={token} oversight={organizationId} /></TabsContent>
      {center.data.can_manage_catalog && <TabsContent value="catalog">
        <OversightInstitutionCatalog institution={id} organization={organizationId} token={token} />
      </TabsContent>}
    </Tabs>
  </section>
}
