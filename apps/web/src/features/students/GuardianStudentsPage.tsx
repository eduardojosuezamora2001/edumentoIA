import { useState } from "react"
import { useParams } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { z } from "zod"
import { PageHeading } from "../../components/WorkspaceUI"
import { PageLoading } from "../../components/PageLoading"
import { useAuth } from "../auth/provider"
import { api } from "../../services/http"
import { AcademicRecord, academicRecordSchema, StudentRequestError } from "./AcademicRecord"
import { TransferInbox } from "./InstitutionTransfers"

const linkedSchema = z.object({
  record_id: z.guid(), display_name: z.string(), relationship_type: z.string(),
  can_view_attendance: z.boolean(), can_view_grades: z.boolean(),
})

export function GuardianStudentsPage({ transfersOnly = false }: { transfersOnly?: boolean }) {
  const { institutionId = "" } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("students")
  const [selected, setSelected] = useState("")
  const base = `/institutions/${institutionId}`
  const token = session?.user.id ?? ""
  const valid = z.guid().safeParse(institutionId).success && !!token
  const students = useQuery({
    queryKey: ["guardian-students", institutionId, token], enabled: valid && !transfersOnly,
    queryFn: ({ signal }) => api(`${base}/guardians/me/students`, token, z.array(linkedSchema), { signal }),
  })
  const current = students.data?.find(student => student.record_id === selected) ?? students.data?.[0]
  const recordId = current?.record_id
  const record = useQuery({
    queryKey: ["guardian-record", institutionId, recordId, token], enabled: valid && !transfersOnly && !!recordId,
    queryFn: ({ signal }) => api(`${base}/guardians/me/students/${recordId}/record`, token, academicRecordSchema, { signal }),
  })
  if (!valid) return <p role="alert">{t("invalidScope")}</p>
  return <div className="grid gap-6">
    <PageHeading title={t(transfersOnly ? "transfers" : "familyStudents")} description={t("guardianAccessHint")} />
    {transfersOnly ? <TransferInbox institutionId={institutionId} token={token} guardian /> : (
      <section className="grid gap-4">
        {(students.isPending || (current && record.isPending)) && <PageLoading />}
        <StudentRequestError error={students.error || record.error} />
        {students.isSuccess && !students.data.length && <p>{t("emptyLinkedStudents")}</p>}
        {students.data && students.data.length > 1 && <ul className="flex flex-wrap gap-2">
          {students.data.map(student => <li key={student.record_id}>
            <Button type="button" variant={recordId === student.record_id ? "default" : "outline"}
              aria-pressed={recordId === student.record_id}
              onClick={() => setSelected(student.record_id)}>{student.display_name}</Button>
          </li>)}
        </ul>}
        {current && record.data && <AcademicRecord key={recordId} record={record.data} activities family
          canViewAttendance={current.can_view_attendance} canViewGrades={current.can_view_grades} />}
      </section>
    )}
  </div>
}
