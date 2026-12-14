import { PendingButton } from "../../components/PendingButton"
import { useState } from "react"
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link, Navigate, useParams } from "react-router-dom"
import { isRouteAccessDenied } from "../../routes/workspace-access"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button, buttonVariants } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { PageHeading } from "../../components/WorkspaceUI"
import { Choice } from "../academic/CatalogScopeFields"
import { allOptions, classroomResult, teacherOption, teachingOption } from "../academic/classroom-setup-options"
import { post } from "../academic/catalog-contract"
import { useAuth } from "../auth/provider"
import { api } from "../../services/http"
import { contextOptions, useManagedInstitutions } from "../institutional/directory"
import { classroomManagementOptions } from "../../services/classroom"

const entity = z.object({ id: z.guid() })
const studentList = z.array(entity.extend({ display_name: z.string() }))

export function CreateClassroomPage() {
  const { institutionId } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("academic")
  const userId = session?.user.id ?? ""
  const [chosen, setChosen] = useState("")
  const context = useQuery({ ...contextOptions(userId), enabled: !institutionId && !!userId })
  const institutions = context.data?.institutions.filter(item => item.status === "active") ?? []
  const { managed: candidates, checking } = useManagedInstitutions(institutions, userId)
  const id = institutionId ?? chosen
  const valid = !!userId && z.guid().safeParse(id).success
  const permission = useQuery({ ...classroomManagementOptions(id, userId), enabled: valid })
  if ((!institutionId && context.isSuccess && !checking && !candidates.length) ||
    permission.data?.manage === false || isRouteAccessDenied(permission.error, true))
    return <Navigate to="/" replace />
  return <>
    <PageHeading title={t("createClassroom")} />
    {!institutionId && <>
      <Choice name="institution" label={t("common:institution")} value={chosen} onChange={setChosen} options={candidates.map(item => ({ id: item.id, label: item.name }))} />
      {context.isPending || checking ? <p role="status">{t("loading")}</p>
        : context.isError ? <p role="alert">{t("requestError")}</p>
        : !candidates.length && <p>{t("common:forbidden")}</p>}
    </>}
    {valid && (permission.isPending ? <p role="status">{t("loading")}</p>
      : permission.data?.manage ? <ClassroomSetup key={id + "/" + userId} institution={id} userId={userId} />
      : <p role="alert">{t("common:forbidden")}</p>)}
  </>
}

function ClassroomSetup({ institution, userId }: { institution: string; userId: string }) {
  const { t } = useTranslation("academic")
  const cache = useQueryClient()
  const base = "/institutions/" + institution
  const catalog = base + "/academic-catalog"
  const [step, setStep] = useState("setup")
  const [subject, setSubject] = useState("")
  const [section, setSection] = useState("")
  const [campus, setCampus] = useState("")
  const [period, setPeriod] = useState("")
  const [code, setCode] = useState("")
  const [capacity, setCapacity] = useState(40)
  const [teachers, setTeachers] = useState<string[]>([])
  const [students, setStudents] = useState<Record<string, string>>({})
  const [search, setSearch] = useState("")
  const [studentPage, setStudentPage] = useState(0)
  const [groupId, setGroupId] = useState("")
  const [reason, setReason] = useState("")
  const [assigned, setAssigned] = useState<string[]>([])
  const [enrolled, setEnrolled] = useState<string[]>([])
  const [complete, setComplete] = useState(false)
  const subjects = useQuery({ queryKey: ["classroom-setup", institution, userId, "subjects"], queryFn: () => api(catalog + "/teaching-options", userId, z.array(teachingOption)) })
  const staff = useQuery({ queryKey: ["classroom-setup", institution, userId, "teachers"], queryFn: () => api(catalog + "/teachers", userId, z.array(teacherOption)) })
  const [sections, campuses, periods, programs] = useQueries({ queries: ["sections", "campuses", "periods", "programs"].map(resource => ({
    queryKey: ["classroom-setup", institution, userId, resource],
    queryFn: () => allOptions(institution, resource, userId),
  })) })
  const roster = useQuery({
    queryKey: ["classroom-setup", institution, userId, "students", search, studentPage], enabled: step === "students",
    queryFn: ({ signal }) => api(base + "/students?" + new URLSearchParams({ search: search.trim(), status: "active", limit: "21", offset: String(studentPage * 20) }), userId, studentList, { signal }),
  })
  const activePeriods = (periods.data ?? []).filter(item => item.status === "active")
  const item = subjects.data?.find(row => row.id === subject)
  const program = programs.data?.find(row => row.id === item?.program_id)
  const directAllowed = program?.allow_direct_enrollment && (program.organization_mode === "course_based" || program.organization_mode === "hybrid")
  const compatibleSections = sections.data?.filter(row => row.status === "active" && row.program_id === item?.program_id && row.level_id === item?.level_id && activePeriods.some(active => active.id === row.period_id)) ?? []
  const options = (rows: { id: string; name?: string; code?: string }[]) => rows.map(row => ({ id: row.id, label: [row.code, row.name].filter(Boolean).join(" · ") || row.id }))
  const ready = !!item && !!campus && capacity > 0 && Number.isInteger(capacity) &&
    (section ? compatibleSections.some(row => row.id === section) : !!directAllowed && activePeriods.some(row => row.id === period && row.program_id === item.program_id) && !!code.trim())
  const studentIds = Object.keys(students)
  const enrollmentReady = !section || !studentIds.length || reason.trim().length >= 3
  const save = useMutation({
    mutationFn: async () => {
      let group = groupId
      for (const teacher of teachers.filter(id => !assigned.includes(id))) {
        const result = await api(catalog + "/classrooms", userId, classroomResult, post({
          program_subject_id: subject, campus_id: campus, capacity, membership_id: teacher,
          ...(section ? { section_id: section } : { period_id: period, code: code.trim() }),
        }))
        group = result.group_id
        setGroupId(group)
        setAssigned(previous => [...previous, teacher])
      }
      if (!group) throw new Error("Missing classroom")
      let failed = false
      for (const id of studentIds.filter(id => !enrolled.includes(id))) {
        const path = base + "/students/" + id
        try {
          if (section) {
            const memberships = await api(path + "/sections", userId, z.array(z.object({ section_id: z.guid(), ended_at: z.string().nullable() })))
            if (!memberships.some(row => row.section_id === section && row.ended_at === null)) {
              await api(path + "/sections", userId, entity, post({ section_id: section, reason: reason.trim() }))
            }
          } else {
            const memberships = await api(path + "/enrollments", userId, z.array(z.object({ group_id: z.guid(), status: z.string() })))
            if (!memberships.some(row => row.group_id === group && row.status === "active")) {
              await api(path + "/enrollments", userId, entity, post({ group_id: group }))
            }
          }
          setEnrolled(previous => [...previous, id])
        } catch {
          failed = true
        }
      }
      if (failed) throw new Error("Some students could not be assigned")
      return group
    },
    onSuccess: () => setComplete(true),
    onSettled: async () => {
      await Promise.all(["classrooms", "academic", "students", "my-groups", "weekly-schedule"].map(key =>
        cache.invalidateQueries({ queryKey: [key, institution] })))
    },
  })
  if ([subjects, staff, sections, campuses, periods, programs].some(query => query.isPending)) return <p role="status">{t("loading")}</p>
  if ([subjects, staff, sections, campuses, periods, programs].some(query => query.isError)) return <p role="alert">{t("requestError")}</p>
  if (complete) return <section className="grid justify-items-start gap-3 rounded-lg border bg-card p-4">
    <p role="status">{t("classroomCreated")}</p>
    <Link className={buttonVariants()} to={base + "/academic/groups"}>{t("groups")}</Link>
  </section>
  const locked = !!groupId || save.isPending
  return <Tabs value={step} onValueChange={setStep} className="gap-4">
    <TabsList variant="line" className="flex-wrap">
      <TabsTrigger value="setup" disabled={save.isPending}>{t("classroomSetup")}</TabsTrigger>
      <TabsTrigger value="students" disabled={!ready || save.isPending}>{t("students:studentList")}</TabsTrigger>
      <TabsTrigger value="teachers" disabled={!ready || !enrollmentReady || save.isPending}>{t("teacher")}</TabsTrigger>
    </TabsList>
    <TabsContent value="setup">
      <form className="grid gap-4 rounded-lg border bg-card p-4 sm:grid-cols-2" onSubmit={event => { event.preventDefault(); setStep("students") }}>
        <fieldset disabled={locked} className="contents">
          <Choice name="subject" label={t("subjects")} value={subject} options={subjects.data ?? []} onChange={value => { setSubject(value); setSection(""); setPeriod("") }} />
          <Choice name="section" label={t("sections")} optional={!!directAllowed} placeholder={directAllowed ? t("catalogDirectCourse") : undefined}
            value={section} options={options(compatibleSections)} onChange={setSection} />
          <Choice name="campus" label={t("campuses")} value={campus} options={options((campuses.data ?? []).filter(row => row.status === "active"))} onChange={setCampus} />
          {!section && directAllowed && <>
            <Choice name="period" label={t("periods")} value={period} options={options(activePeriods.filter(row => row.program_id === item?.program_id))} onChange={setPeriod} />
            <label className="grid gap-1 text-sm">{t("common:territoryCode")}<Input value={code} onChange={event => setCode(event.target.value)} maxLength={40} required /></label>
          </>}
          <label className="grid gap-1 text-sm">{t("catalogInitialCapacity")}<Input type="number" min={1} step={1} value={capacity || ""} onChange={event => setCapacity(Number(event.target.value))} required /></label>
        </fieldset>
        {!subjects.data?.length && <p className="sm:col-span-2"><Link className="underline" to={catalog}>{t("classroomAdoptFirst")}</Link></p>}
        <Button type="submit" className="w-fit" disabled={!ready}>{t("common:nextPage")}</Button>
      </form>
    </TabsContent>
    <TabsContent value="students" className="grid gap-3 rounded-lg border bg-card p-4">
      <p>{t(section ? "classroomSectionEnrollment" : "classroomDirectEnrollment")}</p>
      {section && <label className="grid gap-1 text-sm">{t("common:reason")}<Input maxLength={500} value={reason} onChange={event => setReason(event.target.value)} /></label>}
      <label className="grid gap-1 text-sm">{t("students:search")}<Input type="search" maxLength={100} value={search} onChange={event => { setSearch(event.target.value); setStudentPage(0) }} /></label>
      {roster.isPending ? <p role="status">{t("loading")}</p> : roster.isError ? <p role="alert">{t("requestError")}</p> :
        roster.data.length ? <div className="grid gap-2">{roster.data.slice(0, 20).map(student => <label key={student.id} className="flex items-center gap-2">
          <input type="checkbox" checked={student.id in students} disabled={enrolled.includes(student.id)} onChange={event => {
            const checked = event.target.checked
            setStudents(previous => {
              const next = { ...previous }
              if (checked) next[student.id] = student.display_name
              else delete next[student.id]
              return next
            })
          }} />{student.display_name}
        </label>)}</div> : <p>{t("students:empty")}</p>}
      <p>{t("classroomStudentsSelected", { count: studentIds.length })}</p>
      {!!studentIds.length && <p className="break-words text-sm text-muted-foreground">{Object.values(students).join(", ")}</p>}
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" disabled={!studentPage} onClick={() => setStudentPage(value => value - 1)}>{t("common:previousPage")}</Button>
        <Button variant="outline" disabled={(roster.data?.length ?? 0) <= 20} onClick={() => setStudentPage(value => value + 1)}>{t("common:nextPage")}</Button>
        <Button disabled={!enrollmentReady} onClick={() => setStep("teachers")}>{t("classroomContinueTeachers")}</Button>
      </div>
    </TabsContent>
    <TabsContent value="teachers" className="grid gap-4 rounded-lg border bg-card p-4">
      <fieldset disabled={save.isPending} className="grid gap-2">
        <legend className="mb-2 font-medium">{t("classroomSelectTeachers")}</legend>
        {staff.data?.map(teacher => <label key={teacher.id} className="flex items-center gap-2">
          <input type="checkbox" checked={teachers.includes(teacher.id)} disabled={assigned.includes(teacher.id)}
            onChange={event => { const checked = event.target.checked; setTeachers(previous => checked ? [...previous, teacher.id] : previous.filter(id => id !== teacher.id)) }} />
          {teacher.label}
        </label>)}
      </fieldset>
      {save.isError && <p role="alert" className="text-destructive">{t(groupId ? "classroomPartialSave" : "requestError")}</p>}
      <PendingButton pending={save.isPending} pendingAction="saving" className="w-fit" disabled={!teachers.length || !ready || !enrollmentReady || save.isPending}
        onClick={() => save.mutate()}>{t(save.isPending ? "loading" : groupId ? "classroomRetry" : "createClassroom")}</PendingButton>
    </TabsContent>
  </Tabs>
}
