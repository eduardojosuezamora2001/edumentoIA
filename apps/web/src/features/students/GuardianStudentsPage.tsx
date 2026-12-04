import { StatusBadge } from "../../components/StatusBadge"
import { PageHeading } from "../../components/WorkspaceUI"
import { useState } from "react"
import { Link, useParams } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { z } from "zod"
import { useAuth } from "../auth/provider"
import { api, ApiError } from "../institutional/api"

const linkedSchema = z.object({ record_id: z.guid(), display_name: z.string(), relationship_type: z.string(), can_view_attendance: z.boolean(), can_view_grades: z.boolean() })
const attendanceSchema = z.object({ occurs_on: z.string(), status: z.enum(["present", "absent", "late"]), justified: z.boolean() })
const gradeSchema = z.object({ group_id: z.guid(), activity_id: z.guid(), activity_title: z.string(), points: z.union([z.string(), z.number()]), max_points: z.union([z.string(), z.number()]), recorded_at: z.string() })

function ErrorNotice({ error }: { error: unknown }) {
  const { t } = useTranslation("students")
  const key = error instanceof ApiError ? `error_${error.status}` : "requestError"
  return <p role="alert" className="text-sm text-destructive">{t(key, { defaultValue: t("requestError") })}</p>
}

export function GuardianStudentsPage() {
  const { institutionId = "" } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("students")
  const [selected, setSelected] = useState("")
  const base = `/institutions/${institutionId}`
  const valid = z.guid().safeParse(institutionId).success && !!session
  const token = session?.user.id ?? ""
  const students = useQuery({ queryKey: ["guardian-students", institutionId, session?.user.id], enabled: valid, queryFn: () => api(`${base}/guardians/me/students`, token, z.array(linkedSchema)) })
  const current = students.data?.find(student => student.record_id === selected)
  const attendance = useQuery({ queryKey: ["guardian-attendance", institutionId, selected, session?.user.id], enabled: valid && !!current?.can_view_attendance, queryFn: () => api(`${base}/guardians/me/students/${selected}/attendance`, token, z.array(attendanceSchema)) })
  const grades = useQuery({ queryKey: ["guardian-grades", institutionId, selected, session?.user.id], enabled: valid && !!current?.can_view_grades, queryFn: () => api(`${base}/guardians/me/students/${selected}/grades`, token, z.array(gradeSchema)) })
  if (!valid) return <ErrorNotice error={new Error("invalid scope")}/>
  return <div className="flex flex-col gap-6">
    <PageHeading title={t("myLinkedStudents")} description={t("guardianAccessHint")}
      action={<Link className="text-sm font-medium text-primary underline underline-offset-4" to={base}>{t("back")}</Link>} />
    <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="linked-heading"><h2 id="linked-heading" className="mb-3 text-lg font-medium">{t("linkedStudents")}</h2>
      {students.isPending ? <p role="status">{t("loading")}</p> : students.isError ? <ErrorNotice error={students.error}/> : students.data?.length ? <ul className="divide-y divide-border">{students.data.map(student => <li key={student.record_id} className="flex flex-wrap items-center justify-between gap-3 py-3"><span>{student.display_name} · {student.relationship_type}</span><Button type="button" variant="outline" onClick={() => setSelected(student.record_id)}>{t("viewLinkedStudent")}</Button></li>)}</ul> : <p role="status">{t("emptyLinkedStudents")}</p>}
    </section>
    {current && <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="linked-attendance-heading"><h2 id="linked-attendance-heading" className="mb-3 text-lg font-medium">{current.display_name} · {t("attendance")}</h2>
      {!current.can_view_attendance ? <p role="status" className="text-sm">{t("attendanceNotGranted")}</p> : attendance.isPending ? <p role="status">{t("loading")}</p> : attendance.isError ? <ErrorNotice error={attendance.error}/> : attendance.data?.length ? <ul className="divide-y divide-border">{attendance.data.map((row, index) => <li key={`${row.occurs_on}-${index}`} className="flex flex-wrap justify-between gap-2 py-2 text-sm"><time dateTime={row.occurs_on}>{row.occurs_on}</time><span><StatusBadge status={row.status}>{t(`attendance_${row.status}`)}</StatusBadge>{row.justified ? ` · ${t("attendanceJustified")}` : ""}</span></li>)}</ul> : <p role="status" className="text-sm">{t("emptyAttendance")}</p>}
    </section>}
    {current && <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="linked-grades-heading"><h2 id="linked-grades-heading" className="mb-3 text-lg font-medium">{current.display_name} · {t("grades")}</h2>
      {!current.can_view_grades ? <p role="status" className="text-sm">{t("gradesNotGranted")}</p> : grades.isPending ? <p role="status">{t("loading")}</p> : grades.isError ? <ErrorNotice error={grades.error}/> : grades.data?.length ? <ul className="divide-y divide-border">{grades.data.map(row => <li key={row.activity_id} className="flex flex-wrap justify-between gap-2 py-2 text-sm"><span>{row.activity_title}</span><span>{String(row.points)} / {String(row.max_points)}</span></li>)}</ul> : <p role="status" className="text-sm">{t("emptyGrades")}</p>}
    </section>}
  </div>
}
