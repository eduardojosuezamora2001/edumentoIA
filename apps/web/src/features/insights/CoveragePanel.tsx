import { PendingButton } from "../../components/PendingButton"
import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { coverageSchema, linkSchema, planSchema, read, root, versionSchema, write } from "../../services/insights"

type Activity = { id: string; title: string; status: string }
const control = "min-h-11 rounded-md border border-input bg-background px-3 py-2 text-foreground"

export function CoveragePanel({ institution, group, token, activities }: { institution: string; group: string; token: string; activities: Activity[] }) {
  const { t } = useTranslation("insights")
  const qc = useQueryClient()
  const [version, setVersion] = useState("")
  const [resourceType, setResourceType] = useState<"activity" | "plan">("activity")
  const [resourceId, setResourceId] = useState("")
  const base = root(institution)
  const versions = useQuery({ queryKey: ["coverage-versions", institution, group], queryFn: () => read(`${base}/coverage/groups/${group}/versions`, token, z.array(versionSchema)) })
  const coverage = useQuery({ queryKey: ["coverage", institution, group, version], enabled: !!version, queryFn: () => read(`${base}/coverage/groups/${group}?version_id=${version}`, token, coverageSchema) })
  const plans = useQuery({ queryKey: ["coverage-plans", institution, group], queryFn: () => read(`${base}/curriculum/plans`, token, z.array(planSchema)) })
  const link = useMutation({
    mutationFn: (objective_index: number) => write(`${base}/coverage/groups/${group}/links`, token, linkSchema, { version_id: version, objective_index, activity_id: resourceType === "activity" ? resourceId : null, plan_id: resourceType === "plan" ? resourceId : null }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["coverage", institution, group, version] }),
  })
  const choices = resourceType === "activity" ? activities.filter((item) => item.status === "published" || item.status === "closed") : (plans.data ?? []).filter((item) => item.group_id === group && item.status === "approved").map((item) => ({ id: item.id, title: item.id }))
  return <section className="rounded-lg border border-border p-4" aria-labelledby="coverage-heading">
    <h2 id="coverage-heading" className="text-xl font-semibold">{t("coverageTitle")}</h2><p className="mt-1 text-sm text-muted-foreground">{t("coverageNotice")}</p>
    <div className="mt-4 grid gap-3 sm:grid-cols-3">
      <label className="flex flex-col gap-1 text-sm">{t("publishedCurriculum")}<select className={control} value={version} onChange={(event) => setVersion(event.target.value)}><option value="">{t("selectSource")}</option>{versions.data?.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}</select></label>
      <label className="flex flex-col gap-1 text-sm">{t("resourceType")}<select className={control} value={resourceType} onChange={(event) => { setResourceType(event.target.value as "activity" | "plan"); setResourceId("") }}><option value="activity">{t("activity")}</option><option value="plan">{t("approvedPlan")}</option></select></label>
      <label className="flex flex-col gap-1 text-sm">{t("resource")}<select className={control} value={resourceId} onChange={(event) => setResourceId(event.target.value)}><option value="">{t("selectResource")}</option>{choices.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}</select></label>
    </div>
    {versions.isPending && <p role="status" className="mt-3">{t("loading")}</p>}
    {versions.isError && <p role="alert" className="mt-3">{t("requestError")}</p>}
    {versions.data?.length === 0 && <p className="mt-3 text-sm text-muted-foreground">{t("emptySources")}</p>}
    {coverage.isPending && version && <p role="status" className="mt-3">{t("loading")}</p>}
    {coverage.isError && <p role="alert" className="mt-3">{t("requestError")}</p>}
    {coverage.data && <><p className="mt-4 text-sm">{t("coverageSummary", { linked: coverage.data.linked_activity_count, total: coverage.data.items.length })}</p><ul className="mt-3 divide-y divide-border">{coverage.data.items.map((item) => <li key={item.index} className="flex flex-wrap items-center justify-between gap-3 py-3"><div><p className="font-medium">{item.label}</p><p className="text-sm text-muted-foreground">{t("plannedCount", { count: item.planned_count })} · {t("activityCount", { count: item.activity_count })}</p></div><PendingButton pending={link.isPending} variant="outline" disabled={!resourceId || link.isPending} onClick={() => link.mutate(item.index)}>{t("linkResource")}</PendingButton></li>)}</ul>{!coverage.data.items.length && <p className="mt-3 text-sm text-muted-foreground">{t("emptyObjectives")}</p>}</>}
    {link.isError && <p role="alert" className="mt-3 text-destructive">{t("requestError")}</p>}
    {link.isSuccess && <p role="status" className="mt-3">{t("linked")}</p>}
  </section>
}
