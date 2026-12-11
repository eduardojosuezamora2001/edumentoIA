import { useId, useState } from "react"
import { useMutation, useQueries, useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { useSearchParams } from "react-router-dom"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { FilterHeading, FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { PageHeading } from "../../components/WorkspaceUI"
import { useAuth } from "../auth/provider"
import { contextOptions } from "../institutional/directory"
import { catalogRegulation } from "../academic/catalog-contract"
import { classroomOptions, pathFor } from "../../services/classroom"
import { api } from "../../services/http"
import { TeacherActivities } from "./TeacherActivities"

const items = z.array(z.object({ id: z.guid(), title: z.string(), subject_id: z.guid(), date: z.string() }))
const sections = ["questions", "documents"] as const
type Section = typeof sections[number]
type LibraryRow = { id: string; title: string; date: string; subject_id?: string; group?: string }
const demoSubjects = [["spanish", "Español"], ["math", "Matemáticas"]] as const
const demoRows: Record<Section, LibraryRow[]> = {
  questions: [
    { id: "q1", title: "¿Cuál es la idea principal de un párrafo?", date: "2026-11-19T18:00:00Z", subject_id: "spanish" },
    { id: "q2", title: "¿Qué fracción es equivalente a 2/4?", date: "2026-11-20T18:00:00Z", subject_id: "math" },
  ],
  documents: [
    { id: "d1", title: "Guía de comprensión lectora", date: "2026-11-18T18:00:00Z", subject_id: "spanish" },
    { id: "d2", title: "Planeamiento de fracciones", date: "2026-11-20T18:00:00Z", subject_id: "math" },
  ],
}

export function TeacherLibraryPage() {
  const { t } = useTranslation("classroom")
  const [params] = useSearchParams()
  const token = useAuth().session?.user.id ?? ""
  const context = useQuery({ ...contextOptions(token), enabled: !!token })
  const institutions = context.data?.institutions.filter(item => item.status === "active" && item.has_teacher_role) ?? []
  const [selection, setSelection] = useState(params.get("institution") ?? "")
  const [demo, setDemo] = useState(false)
  const institution = institutions.find(item => item.id === selection) ?? institutions[0]
  return <div className="grid gap-5">
    <PageHeading title={t("teacherLibrary")} />
    {context.isPending ? <p role="status">{t("loading")}</p>
      : context.isError ? <p role="alert">{t("requestError")}</p>
      : !institution ? <p>{t("teacherLibraryUnavailable")}</p>
      : <>
        {import.meta.env.DEV && <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={demo} onChange={event => setDemo(event.target.checked)} />
          {t("teacherLibraryDemo")}
        </label>}
        {institutions.length > 1 && <label className="grid max-w-sm gap-1 text-sm">
          {t("common:institution")}
          <select className="rounded-md border bg-background p-2" value={institution.id} onChange={event => setSelection(event.target.value)}>
            {institutions.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </label>}
        <Tabs defaultValue={demo ? "questions" : "activities"} key={institution.id + String(demo)}>
          <TabsList variant="line" aria-label={t("teacherLibrary")}>
            {!demo && <TabsTrigger value="activities">{t("teacherActivities")}</TabsTrigger>}
            {sections.map(section => <TabsTrigger key={section} value={section}>{t(section === "questions" ? "questions" : "teacherLibraryDocuments")}</TabsTrigger>)}
          </TabsList>
          {!demo && <TabsContent value="activities"><TeacherActivities institution={institution.id} token={token} /></TabsContent>}
          {sections.map(section => <TabsContent key={section} value={section}>
            <LibraryResources institution={institution.id} token={token} section={section} demo={demo} />
          </TabsContent>)}
        </Tabs>
      </>}
  </div>
}

function LibraryResources({ institution, token, section, demo }: { institution: string; token: string; section: Section; demo: boolean }) {
  const { t, i18n } = useTranslation("classroom")
  const id = useId()
  const [subject, setSubject] = useState("")
  const [level, setLevel] = useState("")
  const [date, setDate] = useState("")
  const [page, setPage] = useState(1)
  const [limit, setLimit] = useState(20)
  const rooms = useQuery({ ...classroomOptions(institution, token), enabled: !demo })
  const assigned = (rooms.data ?? []).filter(room => room.teacher)
  const levels = new Map<string, string>(demo
    ? [["spanish", "Tercer grado"], ["math", "Quinto grado"]]
    : assigned.flatMap(room => room.level_id && room.level_name ? [[room.level_id, room.level_name] as const] : []))
  const subjects = new Map<string, string>(demo ? demoSubjects : assigned.flatMap(room => room.subject_id && room.subject_name ? [[room.subject_id, room.subject_name] as const] : []))
  const offset = (page - 1) * limit
  const params = new URLSearchParams({ limit: String(limit + 1), offset: String(offset) })
  if (subject) params.set("subject_id", subject)
  if (level) params.set("level_id", level)
  if (date) params.set("created_on", date)
  const questions = useQuery({
    queryKey: ["teacher-library", institution, token, params.toString()],
    enabled: section === "questions" && !demo,
    queryFn: ({ signal }) => api(pathFor(institution) + "/teacher-library/questions?" + params, token, items, { signal }),
  })
  const classrooms = section === "documents" && !demo ? assigned.filter(room =>
    (!subject || room.subject_id === subject) && (!level || room.level_id === level)) : []
  const documents = useQueries({ queries: classrooms.map(room => ({
    queryKey: ["teacher-library-plan", institution, token, room.id],
    queryFn: ({ signal }: { signal: AbortSignal }) => api(
      pathFor(institution) + "/academic-catalog/classrooms/" + room.id + "/reference",
      token, z.object({ regulation: catalogRegulation.nullish() }), { signal },
    ),
  })) })
  const openDocument = useMutation({
    mutationFn: (group: string) => api(pathFor(institution) + "/academic-catalog/classrooms/" + group + "/reference/source", token, z.object({ url: z.url() })),
    onSuccess: ({ url }) => window.location.assign(url),
  })
  const day = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Costa_Rica", year: "numeric", month: "2-digit", day: "2-digit" })
  const displayDate = new Intl.DateTimeFormat(i18n.language, { dateStyle: "medium", timeZone: "America/Costa_Rica" })
  const plans = new Map(classrooms.flatMap((room, index) => {
    const plan = documents[index]?.data?.regulation
    if (!plan || (date && day.format(new Date(plan.published_at)) !== date)) return []
    return [[plan.id + "/" + room.subject_id, { title: plan.title, date: plan.published_at, subject_id: room.subject_id, group: room.id }] as const]
  }))
  const sample = demo ? demoRows[section].filter(row => (!subject || subject === row.subject_id) &&
    (!level || level === row.subject_id) && (!date || date === row.date.slice(0, 10))) : []
  const rows: LibraryRow[] = demo ? sample.slice(offset, offset + limit) : section === "questions"
    ? (questions.data ?? []).slice(0, limit)
    : Array.from(plans, ([id, plan]) => ({ ...plan, id })).slice(offset, offset + limit)
  const loading = !demo && (rooms.isPending || (section === "questions" ? questions.isPending : documents.some(query => query.isPending)))
  const error = !demo && (rooms.isError || (section === "questions" ? questions.isError : documents.some(query => query.isError)))
  return <FilterLayout presentation="cards">
    <FilterHeading headingAs="h2" title={t(section === "questions" ? "questions" : "teacherLibraryDocuments")} headingVisuallyHidden />
    <div className="flex flex-wrap gap-3 rounded-lg border bg-card p-4">
      <label htmlFor={id + "-subject"} className="grid min-w-48 flex-1 gap-1 text-sm">
        {t("teacherLibrarySubject")}
        <select id={id + "-subject"} className="rounded-md border bg-background p-2" value={subject} onChange={event => { setSubject(event.target.value); setPage(1) }}>
          <option value="">{t("teacherLibraryAllSubjects")}</option>
          {Array.from(subjects, ([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
      </label>
      <label className="grid min-w-40 flex-1 gap-1 text-sm">
        {t("teacherLibraryGrade")}
        <select className="rounded-md border bg-background p-2" value={level} onChange={event => { setLevel(event.target.value); setPage(1) }}>
          <option value="">{t("teacherLibraryAllGrades")}</option>
          {Array.from(levels, ([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
      </label>
      <label className="grid gap-1 text-sm">
        {t(section === "questions" ? "teacherLibraryCreated" : "teacherLibraryPublished")}
        <Input type="date" value={date} onChange={event => { setDate(event.target.value); setPage(1) }} />
      </label>
    </div>
    <FilterPanel>
      <FilterResults filterKey={JSON.stringify([subject, level, date])} limit={limit} page={page} loading={loading}>
        {error && <p role="alert" className="p-3">{t("requestError")}</p>}
        {loading ? <p role="status" className="p-3">{t("loading")}</p> : !rows.length && !error ? <p className="p-3">{t("teacherLibraryEmpty")}</p> : (
          <ul className="grid gap-3 p-1 sm:grid-cols-2 lg:grid-cols-3">
            {rows.map(row => <li key={row.id} className="grid content-start gap-2 rounded-lg border bg-card p-4">
              {row.subject_id && subjects.has(row.subject_id) && <p className="text-xs font-semibold text-primary">{subjects.get(row.subject_id)}</p>}
              <h3 className="break-words font-semibold">{row.title}</h3>
              <time className="text-sm text-muted-foreground" dateTime={row.date}>{displayDate.format(new Date(row.date))}</time>
              {row.group && <Button type="button" variant="outline" className="w-fit" disabled={openDocument.isPending} onClick={() => row.group && openDocument.mutate(row.group)}>
                {t("curriculum:openSource")}
              </Button>}
            </li>)}
          </ul>
        )}
        {openDocument.isError && <p role="alert">{t("requestError")}</p>}
      </FilterResults>
      <FilterPagination limit={limit} page={page} loading={loading} hasPrevious={page > 1}
        hasNext={demo ? sample.length > offset + limit : section === "questions" ? (questions.data?.length ?? 0) > limit : plans.size > offset + limit}
        onLimitChange={size => { setLimit(size); setPage(1) }} previous={() => setPage(page - 1)} next={() => setPage(page + 1)} />
    </FilterPanel>
  </FilterLayout>
}
