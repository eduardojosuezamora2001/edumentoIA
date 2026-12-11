import { useId, useState, type ReactNode } from "react"
import { useQueries, useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Link, Navigate } from "react-router-dom"
import { ArrowDown01Icon, ArrowRight01Icon, Building03Icon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"
import { Button, buttonVariants } from "@workspace/ui/components/button"
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { DropdownMenu, DropdownMenuCheckboxItem, DropdownMenuContent, DropdownMenuGroup, DropdownMenuTrigger } from "@workspace/ui/components/dropdown-menu"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { FilterHeading, FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { FolioBand } from "../../components/FolioBand"
import { useAuth } from "../auth/provider"
import { contextOptions, useManagedInstitutions } from "../institutional/directory"
import { classroomOptions, pathFor, type ClassroomListItem } from "../../services/classroom"

type Classroom = ClassroomListItem & { institutionId: string; institutionName?: string; teacherNames?: string[] }
type Institution = { id: string; name: string }
const normalize = (value: string) => value.normalize("NFD").replace(/\p{M}/gu, "").toLocaleLowerCase()
const folioTones = ["jade", "blue", "clay"] as const

function classroomFolioTone(subject: string) {
  const seed = Array.from(normalize(subject)).reduce((sum, letter) => sum + letter.charCodeAt(0), 0)
  return folioTones[seed % folioTones.length]
}

export function ClassroomDirectory({ rooms, institutions, loading, error, emptyMessage, headingAs, action, manage, readOnly }: {
  rooms: Classroom[]
  institutions?: Institution[]
  loading: boolean
  error: boolean
  emptyMessage?: string
  headingAs?: "h1" | "h2"
  action?: ReactNode
  manage?: boolean
  readOnly?: boolean
}) {
  const { t, i18n } = useTranslation("classroom")
  const id = useId()
  const [search, setSearch] = useState("")
  const [grade, setGrade] = useState("")
  const [selection, setSelection] = useState<string[]>([])
  const [limit, setLimit] = useState(20)
  const [requestedPage, setPage] = useState(1)
  const term = normalize(search.trim())
  const selected = selection.filter(value => institutions?.some(item => item.id === value))
  const grades = [...new Set(rooms.flatMap(room => room.level_name ? [room.level_name] : []))]
    .sort((a, b) => a.localeCompare(b, i18n.resolvedLanguage, { numeric: true }))
  const selectedGrade = grades.includes(grade) ? grade : ""
  const matches = rooms.filter(room =>
    (!selected.length || selected.includes(room.institutionId)) &&
    (!selectedGrade || room.level_name === selectedGrade) &&
    (normalize(room.code).includes(term) || normalize(room.subject_name ?? "").includes(term) ||
      room.teacherNames?.some(name => normalize(name).includes(term)))
  )
  const page = Math.min(requestedPage, Math.max(1, Math.ceil(matches.length / limit)))
  const rows = matches.slice((page - 1) * limit, page * limit)
  const selectedLabel = selected.length
    ? t("classroomInstitutionsSelected", { count: selected.length })
    : t("classroomAllInstitutions")

  return <FilterLayout presentation="cards">
    <FilterHeading title={t("academic:classroomsTab")} headingAs={headingAs} headingVisuallyHidden={headingAs === "h2"}>
      {action}
    </FilterHeading>
    <FieldGroup className="flex flex-wrap items-end gap-3 sm:flex-row">
      <Field className="min-w-0 sm:max-w-sm sm:flex-1 sm:basis-48">
        <FieldLabel htmlFor={id + "-search"}>{t(readOnly ? "students:familyClassSearch" : "common:directorySearch")}</FieldLabel>
        <Input id={id + "-search"} type="search" value={search} onChange={event => { setSearch(event.target.value); setPage(1) }} />
      </Field>
      {grades.length > 0 && <Field className="min-w-0 sm:max-w-56 sm:flex-1 sm:basis-40">
        <FieldLabel htmlFor={id + "-grade"}>{t("teacherLibraryGrade")}</FieldLabel>
        <NativeSelect id={id + "-grade"} className="w-full" value={selectedGrade}
          onChange={event => { setGrade(event.target.value); setPage(1) }}>
          <NativeSelectOption value="">{t("teacherLibraryAllGrades")}</NativeSelectOption>
          {grades.map(name => <NativeSelectOption key={name} value={name}>{name}</NativeSelectOption>)}
        </NativeSelect>
      </Field>}
      {institutions && <Field className="min-w-0 sm:flex-1 sm:basis-48">
        <FieldLabel htmlFor={id + "-institutions"}>{t("common:institution")}</FieldLabel>
        <DropdownMenu modal={false}>
          <DropdownMenuTrigger id={id + "-institutions"} disabled={!institutions.length}
            render={<Button type="button" variant="outline" className="w-full justify-between" />}>
            <span className="truncate">{selectedLabel}</span>
            <HugeiconsIcon icon={ArrowDown01Icon} aria-hidden="true" />
          </DropdownMenuTrigger>
          <DropdownMenuContent align="start" className="max-h-64 w-64 overflow-y-auto">
            <DropdownMenuGroup>
              {institutions.map(item => <DropdownMenuCheckboxItem key={item.id}
                checked={selected.includes(item.id)} closeOnClick={false}
                onCheckedChange={checked => {
                  setSelection(values => checked ? [...values, item.id] : values.filter(value => value !== item.id))
                  setPage(1)
                }}>
                {item.name}
              </DropdownMenuCheckboxItem>)}
            </DropdownMenuGroup>
          </DropdownMenuContent>
        </DropdownMenu>
      </Field>}
      <p role="status" className="text-sm text-muted-foreground sm:ml-auto">{t("classroomResults", { visible: rows.length, total: matches.length })}</p>
    </FieldGroup>
    <FilterPanel>
      <FilterResults filterKey={JSON.stringify([term, selected, selectedGrade])} limit={limit} page={page} loading={loading}>
        {<>
          {error && <p role="alert" className="p-3 text-sm text-destructive">{t("requestError")}</p>}
          {loading && !rooms.length ? <p role="status" className="p-3">{t("loading")}</p>
            : rows.length ? <ul className="grid gap-4 p-1 sm:grid-cols-2 xl:grid-cols-3">
              {rows.map(room => <li key={room.institutionId + "/" + room.id} className="relative min-w-0">
                <Card className="h-full gap-3 pt-0">
                  <FolioBand tone={classroomFolioTone(room.subject_name || room.code)}>{room.code}</FolioBand>
                  <CardHeader>
                    <CardTitle className="wrap-break-word">{room.subject_name || room.code}</CardTitle>
                  </CardHeader>
                  {room.institutionName && <CardContent className="flex items-start gap-2 text-muted-foreground">
                    <HugeiconsIcon icon={Building03Icon} aria-hidden="true" className="size-4 shrink-0" />
                    <span className="min-w-0 break-words">{room.institutionName}</span>
                  </CardContent>}
                  {room.teacherNames && <CardContent className="text-muted-foreground">
                    <dl>
                      <dt className="font-medium text-foreground">{t("students:familyClassTeachers")}</dt>
                      <dd>{room.teacherNames.join(", ") || t("students:familyClassNoTeacher")}</dd>
                    </dl>
                  </CardContent>}
                  {!readOnly && <CardFooter className="mt-auto justify-end px-4 py-2">
                    <Link className={buttonVariants({ variant: "link", size: "sm", className: "after:absolute after:inset-0 after:rounded-xl focus-visible:after:ring-2 focus-visible:after:ring-ring" })} aria-label={t("classroomOpenNamed", { name: room.subject_name || room.code })}
                      to={pathFor(room.institutionId) + "/classrooms/" + room.id + (manage ? "/insights?section=analytics" : "")}>
                      {t("classroomOpen")}
                      <HugeiconsIcon icon={ArrowRight01Icon} data-icon="inline-end" aria-hidden="true" />
                    </Link>
                  </CardFooter>}
                </Card>
              </li>)}
            </ul> : (!error || rooms.length > 0) && <p role="status" className="p-3 text-muted-foreground">
              {rooms.length ? t("noMatchingClassrooms") : emptyMessage ?? t("noAssignedClassrooms")}
            </p>}
        </>}
      </FilterResults>
      <FilterPagination
        limit={limit}
        page={page}
        totalPages={Math.max(1, Math.ceil(matches.length / limit))}
        loading={loading}
        onLimitChange={size => { setLimit(size); setPage(1) }}
        hasPrevious={page > 1}
        hasNext={page * limit < matches.length}
        previous={() => setPage(page - 1)}
        next={() => setPage(page + 1)}
      />
    </FilterPanel>
  </FilterLayout>
}

export function AllClassroomsPage() {
  const { session } = useAuth()
  const { t } = useTranslation("classroom")
  const userId = session?.user.id ?? ""
  const context = useQuery({ ...contextOptions(userId), enabled: !!userId })
  const oversight = context.data?.organizations.find(item => item.can_read_academic_directory)
  const institutions = (context.data?.institutions ?? []).filter(item => item.status === "active")
  const { managed, checking } = useManagedInstitutions(institutions, userId)
  const checkingAccess = context.isPending || checking
  const queries = useQueries({ queries: institutions.map(item => ({
    ...classroomOptions(item.id, userId), enabled: !oversight && !checkingAccess && !managed.length,
  })) })
  if (oversight) return <Navigate replace to={`/organizations/${oversight.id}/academic-oversight`} />
  if (managed.length === 1 && !checkingAccess) {
    return <Navigate replace to={pathFor(managed[0].id) + "/classrooms"} />
  }
  if (managed.length > 1) return <section className="grid gap-4">
    <h1 className="text-2xl font-semibold">{t("academic:classroomsTab")}</h1>
    <p>{t("classroomSeparateCenters")}</p>
    <ul className="grid gap-2">{managed.map(item => <li key={item.id}>
      <Link className={buttonVariants({ variant: "outline" })} to={pathFor(item.id) + "/classrooms"}>{item.name}</Link>
    </li>)}</ul>
  </section>
  const rooms = institutions.flatMap((item, index) => (queries[index].data ?? []).map(room => ({
    ...room, institutionId: item.id, institutionName: item.name,
  })))
  return <ClassroomDirectory
    rooms={rooms} institutions={institutions.length > 1 ? institutions : undefined}
    loading={checkingAccess || queries.some(query => query.isFetching)}
    error={context.isError || queries.some(query => query.isError)}
    emptyMessage={t("noAssignedClassrooms")}
  />
}
