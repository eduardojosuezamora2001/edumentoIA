import { Link, Navigate, useParams } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { PageHeading } from "../../components/WorkspaceUI"
import { useAuth } from "../auth/provider"
import { api } from "../../services/http"
import { academicRecordSchema, StudentRequestError } from "./AcademicRecord"
import { isRouteAccessDenied } from "../../routes/workspace-access"
import { StudentHistoryTabs } from "./StudentHistoryTabs"

export function MyAcademicRecordPage() {
  const { institutionId = "" } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("students")
  const base = `/institutions/${institutionId}`
  const token = session?.user.id ?? ""
  const valid = z.guid().safeParse(institutionId).success && !!token
  const history = useQuery({
    queryKey: ["own-academic-history", institutionId, token], enabled: valid,
    queryFn: ({ signal }) => api(`${base}/my/academic-history`, token, z.array(academicRecordSchema), { signal }),
  })
  if (!valid) return <p role="alert">{t("invalidScope")}</p>
  if (isRouteAccessDenied(history.error, true)) return <Navigate to="/" replace />
  const records = history.data ?? []
  return <div className="grid gap-6">
    <PageHeading title={records[0]?.student_name ?? t("myAcademicRecord")} description={t("recordHistoryHint")}
      action={<Link className="text-sm text-primary underline" to={base}>{t("back")}</Link>} />
    {history.isPending && <p role="status">{t("loading")}</p>}
    <StudentRequestError error={history.error} />
    {history.isSuccess && <StudentHistoryTabs records={records} scope={{ base, token }} />}
  </div>
}
