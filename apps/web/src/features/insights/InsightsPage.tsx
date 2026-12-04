import { useState } from "react"
import { PageHeading } from "../../components/WorkspaceUI"
import { useQuery } from "@tanstack/react-query"
import { Link, useParams, useSearchParams } from "react-router-dom"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { activitySchema, pathFor } from "../classroom/api"
import { useAuth } from "../auth/provider"
import { api } from "../institutional/api"
import { AnalyticsPanel } from "./AnalyticsPanel"
import { CoveragePanel } from "./CoveragePanel"
import { MonitoringPanel } from "./MonitoringPanel"
import { RecommendationsPanel } from "./RecommendationsPanel"
import { UsagePanel } from "./UsagePanel"

type Section = "monitor" | "analytics" | "coverage" | "recommendations" | "usage"
const sections: Section[] = ["monitor", "analytics", "coverage", "recommendations", "usage"]

export function InsightsPage() {
  const { institutionId = "", groupId = "" } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("insights")
  const [params] = useSearchParams()
  const requestedSection = params.get("section") as Section | null
  const [section, setSection] = useState<Section>(requestedSection && sections.includes(requestedSection) ? requestedSection : "monitor")
  const token = session?.user.id ?? ""
  const valid = z.guid().safeParse(institutionId).success && z.guid().safeParse(groupId).success && !!token
  const activities = useQuery({
    queryKey: ["insights-activities", institutionId, groupId], enabled: valid && (section === "monitor" || section === "coverage"),
    queryFn: () => api(`${pathFor(institutionId)}/classrooms/${groupId}/activities?limit=100`, token, z.array(activitySchema)),
  })
  if (!valid) return <p role="alert">{t("invalidRoute")}</p>
  const summaries = (activities.data ?? []).map((item) => ({ id: item.id, title: item.content.title, status: item.status, kind: item.content.kind }))
  const exams = summaries.filter((item) => (item.kind === "exam" || item.kind === "quiz") && item.status === "published")
  return <div className="flex flex-col gap-5">
    <PageHeading title={t("title")} description={t("groupScope")}
      action={<Link className="text-sm font-medium text-primary underline underline-offset-4" to={`/institutions/${institutionId}/classrooms/${groupId}`}>{t("backToClassroom")}</Link>} />
    <nav className="flex gap-2 overflow-x-auto border-b border-border pb-2" aria-label={t("sections")}>{sections.map((item) => <button key={item} type="button" className={`min-h-11 shrink-0 rounded-md px-3 text-sm ${section === item ? "bg-muted font-medium" : "hover:bg-muted"}`} aria-current={section === item ? "page" : undefined} onClick={() => setSection(item)}>{t(`section_${item}`)}</button>)}</nav>
    {section === "monitor" && <MonitoringPanel institution={institutionId} token={token} exams={exams} />}
    {section === "analytics" && <AnalyticsPanel institution={institutionId} group={groupId} token={token} />}
    {section === "coverage" && <CoveragePanel institution={institutionId} group={groupId} token={token} activities={summaries} />}
    {section === "recommendations" && <RecommendationsPanel institution={institutionId} group={groupId} token={token} />}
    {section === "usage" && <UsagePanel institution={institutionId} token={token} />}
    {activities.isError && section !== "analytics" && section !== "usage" && <p role="alert" className="text-sm text-muted-foreground">{t("activitiesUnavailable")}</p>}
  </div>
}
