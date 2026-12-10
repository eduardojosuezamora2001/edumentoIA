import { useState, type ReactNode } from "react"
import { ArrowRight01Icon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Link } from "react-router-dom"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@workspace/ui/components/collapsible"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { api } from "../../services/http"
import type { Activity } from "../../services/classroom"
import courseCopy from "../../i18n/locales/es-CR/classroom.json"
import { StudentConduct } from "./StudentConduct"
import { StudentCourseGrades } from "./StudentCourseGrades"

const sessionsSchema = z.array(z.object({ id: z.guid(), occurs_on: z.string(), label: z.string() }))
const schoolTimezone = "America/Costa_Rica"
const schoolDay = new Intl.DateTimeFormat("sv-SE", { timeZone: schoolTimezone })

function CourseSection({ title, date, open, onOpenChange, children }: {
  title: string
  date?: { value: string; label: string }
  open: boolean
  onOpenChange: (open: boolean) => void
  children: ReactNode
}) {
  return (
    <Collapsible open={open} onOpenChange={onOpenChange} className="min-w-0 rounded-xl border bg-card">
      <h2>
        <CollapsibleTrigger className="group flex w-full items-center gap-4 rounded-xl px-4 py-4 text-start hover:bg-muted/50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring sm:px-6">
          <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-accent text-accent-foreground">
            <HugeiconsIcon icon={ArrowRight01Icon} aria-hidden="true" className="size-4 transition-transform group-aria-expanded:rotate-90 motion-reduce:transition-none" />
          </span>
          <span className="grid min-w-0 gap-1">
            <span className="text-lg leading-tight font-semibold wrap-anywhere sm:text-xl">{title}</span>
            {date ? <time dateTime={date.value} className="text-sm text-muted-foreground capitalize">{date.label}</time> : null}
          </span>
        </CollapsibleTrigger>
      </h2>
      <CollapsibleContent className="grid gap-3 border-t p-4 sm:p-6">
        {children}
      </CollapsibleContent>
    </Collapsible>
  )
}

export function StudentCourseHeading({ name, code }: { name: string; code?: string | null }) {
  const { t } = useTranslation("classroom")
  return (
    <header className="flex flex-col gap-3">
      <Link to="/classrooms" className="w-fit text-sm text-primary hover:underline">
        {t("studentCourses")}
      </Link>
      <div className="folio-band rounded-xl bg-folio-jade px-6 py-7 text-folio-jade-ink sm:px-8 sm:py-10">
        {code ? <p className="mb-2 text-sm font-medium">{code}</p> : null}
        <h1 className="text-3xl font-semibold wrap-anywhere sm:text-4xl">{name}</h1>
      </div>
    </header>
  )
}

export function StudentCourse({
  endpoint, token, activities, pending, error, renderActivity, pagination,
}: {
  endpoint: string
  token: string
  activities: Activity[]
  pending: boolean
  error: boolean
  renderActivity: (activity: Activity) => ReactNode
  pagination: ReactNode
}) {
  const { t, i18n } = useTranslation("classroom")
  const courseEndpoint = endpoint.replace(/\/sessions$/, "")
  const [openSections, setOpenSections] = useState(() => new Set(["general"]))
  const sessions = useQuery({
    queryKey: ["student-course-sessions", endpoint, token],
    queryFn: ({ signal }) => api(endpoint, token, sessionsSchema, { signal }),
  })
  const days = new Map<string, string[]>()
  for (const session of sessions.data ?? []) {
    const labels = days.get(session.occurs_on) ?? []
    if (session.label) labels.push(session.label)
    days.set(session.occurs_on, labels)
  }
  const dateLabel = new Intl.DateTimeFormat(i18n.language, { dateStyle: "full", timeZone: "UTC" })
  const work = activities.filter(activity => activity.content.kind !== "material")
  const activitiesByDay = new Map<string, Activity[]>()
  const otherActivities: Activity[] = []
  for (const activity of activities) {
    const day = schoolDay.format(new Date(activity.content.opens_at))
    if (!days.has(day)) {
      otherActivities.push(activity)
      continue
    }
    const items = activitiesByDay.get(day) ?? []
    items.push(activity)
    activitiesByDay.set(day, items)
  }
  const activityStatus = pending ? <p role="status">{t("loading")}</p>
    : error ? <p role="alert">{t("requestError")}</p> : null
  const sectionIds = ["general", ...days.keys()]
  const allOpen = sectionIds.every(id => openSections.has(id))
  function setSectionOpen(id: string, open: boolean) {
    setOpenSections(previous => {
      const next = new Set(previous)
      if (open) next.add(id)
      else next.delete(id)
      return next
    })
  }

  return (
    <Tabs defaultValue="sessions" className="min-w-0 gap-5">
      <TabsList variant="line" aria-label={t("sections")}>
        <TabsTrigger value="sessions">{t("studentCourseTab", { defaultValue: courseCopy.studentCourseTab })}</TabsTrigger>
        <TabsTrigger value="work">{t("studentWork")}</TabsTrigger>
        <TabsTrigger value="grades">{t("studentGradeTab")}</TabsTrigger>
        <TabsTrigger value="conduct">{t("studentConductTab")}</TabsTrigger>
      </TabsList>
      <TabsContent value="sessions" className="grid gap-4">
        <div className="flex justify-end">
          <Button type="button" variant="ghost" size="sm" onClick={() => setOpenSections(new Set(allOpen ? [] : sectionIds))}>
            {allOpen
              ? t("studentCollapseSections", { defaultValue: courseCopy.studentCollapseSections })
              : t("studentExpandSections", { defaultValue: courseCopy.studentExpandSections })}
          </Button>
        </div>
        <CourseSection title={t("studentGeneral", { defaultValue: courseCopy.studentGeneral })} open={openSections.has("general")} onOpenChange={open => setSectionOpen("general", open)}>
          {activityStatus ?? (sessions.isPending ? null : otherActivities.length
            ? otherActivities.map(renderActivity)
            : <p className="text-sm text-muted-foreground">{t("studentNoGeneralActivities")}</p>)}
        </CourseSection>
        {sessions.isPending ? <p role="status">{t("loading")}</p> : null}
        {sessions.isError ? <p role="alert">{t("studentSessionError")}</p> : null}
        {sessions.data?.length === 0 ? <p className="text-muted-foreground">{t("studentNoSessions")}</p> : null}
        {Array.from(days, ([day, labels]) => {
          const formattedDay = dateLabel.format(new Date(day + "T00:00:00Z"))
          const items = activitiesByDay.get(day)
          return <CourseSection
            key={day}
            title={labels.join(" · ") || t("studentSessionOn", { date: formattedDay })}
            date={labels.length ? { value: day, label: formattedDay } : undefined}
            open={openSections.has(day)}
            onOpenChange={open => setSectionOpen(day, open)}
          >
            {activityStatus ?? (items?.length ? items.map(renderActivity)
              : <p className="text-sm text-muted-foreground">{t("studentNoSessionActivities")}</p>)}
          </CourseSection>
        })}
        {pagination}
      </TabsContent>
      <TabsContent value="work" className="grid gap-4">
        {activityStatus ?? (work.length ? work.map(renderActivity) : <p>{t("studentNoWork")}</p>)}
        {pagination}
      </TabsContent>
      <TabsContent value="grades" className="grid gap-4">
        <StudentCourseGrades endpoint={`${courseEndpoint}/activities`} token={token} />
      </TabsContent>
      <TabsContent value="conduct">
        <StudentConduct endpoint={`${courseEndpoint}/my-conduct`} token={token} />
      </TabsContent>
    </Tabs>
  )
}
