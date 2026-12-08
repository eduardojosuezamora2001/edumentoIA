import type { ReactNode } from "react"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Link } from "react-router-dom"
import { z } from "zod"
import { Card, CardDescription, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { api } from "../../services/http"
import type { Activity } from "../../services/classroom"

const sessionsSchema = z.array(z.object({ id: z.guid(), occurs_on: z.string(), label: z.string() }))
const schoolTimezone = "America/Costa_Rica"
const schoolDay = new Intl.DateTimeFormat("sv-SE", { timeZone: schoolTimezone })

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
  const sessions = useQuery({
    queryKey: ["student-course-sessions", endpoint, token],
    queryFn: ({ signal }) => api(endpoint, token, sessionsSchema, { signal }),
  })
  const days = new Map<string, string[]>()
  for (const session of sessions.data ?? []) {
    const labels = days.get(session.occurs_on) ?? []
    days.set(session.occurs_on, [...labels, session.label])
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

  return (
    <Tabs defaultValue="sessions" className="min-w-0 gap-5">
      <TabsList variant="line" aria-label={t("sections")}>
        <TabsTrigger value="sessions">{t("studentSessions")}</TabsTrigger>
        <TabsTrigger value="work">{t("studentWork")}</TabsTrigger>
      </TabsList>
      <TabsContent value="sessions" className="grid gap-5">
        {sessions.isPending ? <p role="status">{t("loading")}</p> : null}
        {sessions.isError ? <p role="alert">{t("studentSessionError")}</p> : null}
        {sessions.data?.length === 0 ? <p className="text-muted-foreground">{t("studentNoSessions")}</p> : null}
        {activityStatus}
        {Array.from(days, ([day, labels]) => (
          <section key={day} aria-labelledby={`session-${day}`} className="grid gap-3">
            <Card className="bg-muted/40">
              <CardHeader>
                <CardTitle>
                  <h2 id={`session-${day}`}>{dateLabel.format(new Date(day + "T00:00:00Z"))}</h2>
                </CardTitle>
                <CardDescription>{labels.join(" · ")}</CardDescription>
              </CardHeader>
            </Card>
            {activitiesByDay.get(day)?.map(renderActivity)}
          </section>
        ))}
        {otherActivities.length > 0 ? (
          <section className="grid gap-3" aria-labelledby="other-course-activities">
            <h2 id="other-course-activities" className="text-lg font-semibold">{t("studentOtherActivities")}</h2>
            {otherActivities.map(renderActivity)}
          </section>
        ) : null}
        {pagination}
      </TabsContent>
      <TabsContent value="work" className="grid gap-4">
        {activityStatus ?? (work.length ? work.map(renderActivity) : <p>{t("studentNoWork")}</p>)}
        {pagination}
      </TabsContent>
    </Tabs>
  )
}
