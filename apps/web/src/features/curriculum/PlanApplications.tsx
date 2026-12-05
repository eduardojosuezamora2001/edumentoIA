import { PendingButton } from "../../components/PendingButton"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Input } from "@workspace/ui/components/input"
import { z } from "zod"
import { api } from "../../services/http"
import { input, root, send } from "../../services/curriculum"

const applicationSchema = z.object({
  id: z.guid(), plan_id: z.guid(), plan_revision: z.number(), progress: z.number(),
  revision: z.number(), notes: z.string(),
})

type Application = z.infer<typeof applicationSchema>
type Scope = { institution: string; group: string; token: string }

function PlanProgress({ institution, group, token, entry }: Scope & { entry: Application }) {
  const { t } = useTranslation("curriculum")
  const cache = useQueryClient()
  const save = useMutation({
    mutationFn: (body: { progress: number; notes: string }) => send(
      `${root(institution)}/plan-applications/${entry.id}`, token, applicationSchema,
      { ...body, revision: entry.revision }, "PATCH"
    ),
    onSuccess: (updated) => {
      cache.setQueryData<Application[]>(["plan-applications", institution, group, token],
        (items) => items?.map((item) => item.id === updated.id ? updated : item))
    },
  })
  return (
    <form className="flex flex-col gap-2 border-b border-border py-3 last:border-0" onSubmit={(event) => {
      event.preventDefault()
      const values = new FormData(event.currentTarget)
      save.mutate({ progress: Number(values.get("progress")), notes: String(values.get("notes") ?? "") })
    }}>
      <p className="text-sm text-muted-foreground">{entry.plan_id.slice(0, 8)} · v{entry.plan_revision}</p>
      <label className="text-sm">{t("planProgress")}
        <Input name="progress" type="number" defaultValue={entry.progress} min={0} max={100} required />
      </label>
      <label className="text-sm">{t("planNotes")}
        <textarea className={input} name="notes" defaultValue={entry.notes} maxLength={2000} />
      </label>
      <PendingButton pending={save.isPending} type="submit" className="w-fit">{t("reportPlanProgress")}</PendingButton>
      {save.isError && <p role="alert">{t("requestError")}</p>}
      {save.isSuccess && <p role="status">{t("progressSaved")}</p>}
    </form>
  )
}

export function PlanApplications({ institution, group, token, plan }: Scope & {
  plan: { id: string; revision: number; status: string } | undefined
}) {
  const { t } = useTranslation("curriculum")
  const cache = useQueryClient()
  const key = ["plan-applications", institution, group, token]
  const applications = useQuery({
    queryKey: key,
    queryFn: () => api(`${root(institution)}/groups/${group}/plan-applications`, token, z.array(applicationSchema)),
  })
  const apply = useMutation({
    mutationFn: (base: { id: string; revision: number }) => send(
      `${root(institution)}/plans/${base.id}/applications`, token, applicationSchema,
      { group_id: group, plan_revision: base.revision }
    ),
    onSuccess: () => cache.invalidateQueries({ queryKey: key }),
  })
  return (
    <section className="flex flex-col gap-2">
      <h3 className="font-medium">{t("appliedPlans")}</h3>
      {plan?.status === "approved" && (
        <PendingButton pending={apply.isPending} className="w-fit" type="button" variant="outline" onClick={() => apply.mutate(plan)}>
          {t("applyCurrentPlan")}
        </PendingButton>
      )}
      {applications.isPending && <p role="status">{t("loading")}</p>}
      {(applications.isError || apply.isError) && <p role="alert">{t("requestError")}</p>}
      {applications.data?.map((entry) => <PlanProgress key={entry.id} institution={institution} group={group} token={token} entry={entry} />)}
    </section>
  )
}
