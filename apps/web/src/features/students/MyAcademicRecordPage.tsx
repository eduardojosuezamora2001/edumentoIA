import { StatusBadge } from "../../components/StatusBadge"
import { PageHeading } from "../../components/WorkspaceUI"
import { Link, useParams } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { useAuth } from "../auth/provider"
import { api, ApiError } from "../institutional/api"

const attendanceSchema = z.object({ occurs_on: z.string(), status: z.enum(["present", "absent", "late"]), justified: z.boolean() })
const gradeSchema = z.object({ group_id: z.guid(), activity_id: z.guid(), activity_title: z.string(), points: z.union([z.string(), z.number()]), max_points: z.union([z.string(), z.number()]), recorded_at: z.string() })

function ErrorNotice({ error }: { error: unknown }) {
  const { t } = useTranslation("students")
  const key = error instanceof ApiError ? `error_${error.status}` : "requestError"
  return <p role="alert" className="text-sm text-destructive">{t(key, { defaultValue: t("requestError") })}</p>
}

export function MyAcademicRecordPage() {
  const { institutionId = "" } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("students")
  const base = `/institutions/${institutionId}`
  const valid = z.guid().safeParse(institutionId).success && !!session
  const token = session?.user.id ?? ""
  const attendance = useQuery({ queryKey: ["own-attendance", institutionId, session?.user.id], enabled: valid, queryFn: () => api(`${base}/my/attendance`, token, z.array(attendanceSchema)) })
  const grades = useQuery({ queryKey: ["own-grades", institutionId, session?.user.id], enabled: valid, queryFn: () => api(`${base}/my/grades`, token, z.array(gradeSchema)) })
  if (!valid) return <p role="alert">{t("invalidScope")}</p>
  return <div className="flex flex-col gap-6">
    <PageHeading title={t("myAcademicRecord")} description={t("ownRecordHint")}
      action={<Link className="text-sm font-medium text-primary underline underline-offset-4" to={base}>{t("back")}</Link>} />
    <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="own-attendance-heading"><h2 id="own-attendance-heading" className="mb-3 text-lg font-medium">{t("attendance")}</h2>{attendance.isPending ? <p role="status">{t("loading")}</p> : attendance.isError ? <ErrorNotice error={attendance.error}/> : attendance.data.length ? <ul className="divide-y divide-border">{attendance.data.map((row, index) => <li key={`${row.occurs_on}-${index}`} className="flex flex-wrap justify-between gap-2 py-2 text-sm"><time dateTime={row.occurs_on}>{row.occurs_on}</time><span><StatusBadge status={row.status}>{t(`attendance_${row.status}`)}</StatusBadge>{row.justified ? ` · ${t("attendanceJustified")}` : ""}</span></li>)}</ul> : <p role="status">{t("emptyAttendance")}</p>}</section>
    <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="own-grades-heading"><h2 id="own-grades-heading" className="mb-3 text-lg font-medium">{t("grades")}</h2>{grades.isPending ? <p role="status">{t("loading")}</p> : grades.isError ? <ErrorNotice error={grades.error}/> : grades.data.length ? <ul className="divide-y divide-border">{grades.data.map(row => <li key={row.activity_id} className="flex flex-wrap justify-between gap-2 py-2 text-sm"><span>{row.activity_title}</span><span>{String(row.points)} / {String(row.max_points)}</span></li>)}</ul> : <p role="status">{t("emptyGrades")}</p>}</section>
  </div>
}
