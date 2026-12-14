import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Link, Navigate, useParams } from "react-router-dom"
import { isRouteAccessDenied } from "../../routes/workspace-access"
import { Badge } from "@workspace/ui/components/badge"
import { buttonVariants } from "@workspace/ui/components/button"
import { z } from "zod"
import { FilterHeading, FilterLayout, FilterPagination, FilterPanel, FilterResults } from "../../components/FilterLayout"
import { api } from "../../services/http"
import { accessSchema, activitySchema, pathFor } from "../../services/classroom"
import { useAuth } from "../auth/provider"

const resultSchema = z.array(z.object({
  id: z.guid(),
  student_name: z.string().nullish(),
  number: z.number(),
  status: z.string(),
}))

export function ActivityResultsPage() {
  const { institutionId = "", groupId = "", activityId = "" } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("classroom")
  const token = session?.user.id ?? ""
  const base = pathFor(institutionId)
  const classroomPath = `${base}/classrooms/${groupId}`
  const activityPath = `${base}/activities/${activityId}`
  const valid = !!token && [institutionId, groupId, activityId].every(id => z.guid().safeParse(id).success)
  const [page, setPage] = useState(1)
  const [limit, setLimit] = useState(20)
  const access = useQuery({
    queryKey: ["classroom-access", institutionId, groupId, token],
    queryFn: ({ signal }) => api(`${classroomPath}/access`, token, accessSchema, { signal }),
    enabled: valid,
  })
  const activity = useQuery({
    queryKey: ["activity-results-title", institutionId, activityId, token],
    queryFn: ({ signal }) => api(activityPath, token, activitySchema, { signal }),
    enabled: access.data?.teacher === true,
  })
  const belongsToClassroom = activity.data?.group_id === groupId
  const results = useQuery({
    queryKey: ["activity-attempts", institutionId, activityId, token, page, limit],
    queryFn: ({ signal }) => api(
      `${activityPath}/attempts?limit=${limit + 1}&offset=${(page - 1) * limit}`,
      token, resultSchema, { signal },
    ),
    enabled: access.data?.teacher === true && belongsToClassroom,
  })
  if (!valid) return <p role="alert">{t("invalidRoute")}</p>
  if (access.isPending) return <p role="status">{t("loading")}</p>
  if (isRouteAccessDenied(access.error, true) || isRouteAccessDenied(activity.error, true) ||
    isRouteAccessDenied(results.error, true) || access.data?.teacher === false ||
    (activity.isSuccess && !belongsToClassroom)) return <Navigate to="/" replace />
  if (access.isError) return <p role="alert">{t("requestError")}</p>

  return <FilterLayout>
    <FilterHeading title={t("results")} description={activity.data?.content.title}>
      <Link to={classroomPath} className={buttonVariants({ variant: "outline" })}>{t("backToClassroom")}</Link>
    </FilterHeading>
    <FilterPanel>
      <FilterResults filterKey={activityId} limit={limit} page={page} loading={results.isFetching}>
        {activity.isError || results.isError ? <p className="p-4" role="alert">{t("requestError")}</p>
          : results.isPending ? <p className="p-4" role="status">{t("loading")}</p>
            : !results.data.length ? <p className="p-4">{t("emptyAttempts")}</p>
              : <table className="w-full text-left text-sm">
                <thead className="bg-muted/40 text-muted-foreground">
                  <tr className="border-b">
                    <th scope="col" className="px-4 py-3 font-medium">{t("resultStudent")}</th>
                    <th scope="col" className="px-4 py-3 font-medium">{t("attempt")}</th>
                    <th scope="col" className="px-4 py-3 font-medium">{t("status")}</th>
                    <th scope="col" className="px-4 py-3 font-medium"><span className="sr-only">{t("viewStudentAnswers")}</span></th>
                  </tr>
                </thead>
                <tbody>
                  {results.data.slice(0, limit).map(row => (
                    <tr key={row.id} className="border-b last:border-b-0">
                      <td className="px-4 py-3 font-medium">{row.student_name || t("unknownStudent")}</td>
                      <td className="px-4 py-3">{row.number}</td>
                      <td className="px-4 py-3"><Badge variant="secondary">{t(row.status)}</Badge></td>
                      <td className="px-4 py-3 text-right">
                        <Link className={buttonVariants({ variant: "outline", size: "sm" })}
                          to={`${classroomPath}/attempts/${row.id}`}
                          state={{ resultsActivityId: activityId }}
                          aria-label={t("viewNamedStudentAnswers", { student: row.student_name || t("unknownStudent"), number: row.number })}>
                          {t("viewStudentAnswers")}
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>}
      </FilterResults>
      <FilterPagination limit={limit} page={page} pageSizes={[10, 20, 50]}
        loading={results.isFetching} hasPrevious={page > 1}
        hasNext={(results.data?.length ?? 0) > limit}
        onLimitChange={size => { setLimit(size); setPage(1) }}
        previous={() => setPage(current => current - 1)} next={() => setPage(current => current + 1)}
      />
    </FilterPanel>
  </FilterLayout>
}
