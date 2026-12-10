import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { FilterPagination } from "../../components/FilterLayout"
import { activitySchema } from "../../services/classroom"
import { api } from "../../services/http"

const gradeRows = z.array(activitySchema)

export function StudentCourseGrades({ endpoint, token }: { endpoint: string; token: string }) {
  const { t, i18n } = useTranslation("classroom")
  const [page, setPage] = useState(1)
  const [limit, setLimit] = useState(10)
  const query = useQuery({
    queryKey: ["student-course-grades", endpoint, token, page, limit],
    queryFn: ({ signal }) => api(
      `${endpoint}?graded_only=true&limit=${limit + 1}&offset=${(page - 1) * limit}`,
      token, gradeRows, { signal },
    ),
  })
  if (query.isPending) return <p role="status">{t("loading")}</p>
  if (query.isError) return <p role="alert">{t("requestError")}</p>

  const number = new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 2 })
  const percent = new Intl.NumberFormat(i18n.language, { style: "percent", maximumFractionDigits: 2 })
  const rows = query.data.slice(0, limit)
  return <>
    {rows.length ? (
      <div className="overflow-x-auto rounded-xl border bg-card">
        <table className="w-full text-sm">
          <thead className="bg-muted/50 text-start text-muted-foreground"><tr>
            <th scope="col" className="px-4 py-3 text-start">{t("studentGradeActivity")}</th>
            <th scope="col" className="px-4 py-3 text-start">{t("studentGradeType")}</th>
            <th scope="col" className="px-4 py-3 text-end">{t("score")}</th>
            <th scope="col" className="px-4 py-3 text-end">{t("gradePercentage")}</th>
          </tr></thead>
          <tbody className="divide-y">{rows.map(activity => {
            const grade = activity.student_grade ?? activity.student_result
            const total = Number(grade?.total_points ?? activity.content.points)
            const earned = grade ? Number(grade.earned_points) : null
            return <tr key={activity.id}>
              <th scope="row" className="min-w-40 px-4 py-3 text-start font-medium">{activity.content.title}</th>
              <td className="px-4 py-3">{t(activity.content.kind)}</td>
              <td className="px-4 py-3 text-end tabular-nums">
                {earned === null ? t("studentGradeUnpublished") : `${number.format(earned)} / ${number.format(total)}`}
              </td>
              <td className="px-4 py-3 text-end tabular-nums">
                {earned !== null && total > 0 ? percent.format(earned / total) : "—"}
              </td>
            </tr>
          })}</tbody>
        </table>
      </div>
    ) : <p className="text-muted-foreground">{t("studentNoGrades")}</p>}
    <FilterPagination limit={limit} page={page} pageSizes={[10, 20, 50]} loading={query.isFetching}
      hasPrevious={page > 1} hasNext={query.data.length > limit}
      onLimitChange={value => { setLimit(value); setPage(1) }}
      previous={() => setPage(page - 1)} next={() => setPage(page + 1)} />
  </>
}
