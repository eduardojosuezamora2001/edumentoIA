import { PendingButton } from "../../components/PendingButton"
import { StatusBadge } from "../../components/StatusBadge"
import { useActionConfirmation } from "../../components/WorkspaceUI"
import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { z } from "zod"
import { api } from "../../services/http"
import { AnswerView } from "./Assistant"
import { GroupReferences } from "./GroupReferences"
import { PlanApplications } from "./PlanApplications"
import { answerSchema, input, panel, root, send } from "../../services/curriculum"

export function Plans({
  institution,
  token,
  aiReady,
}: {
  institution: string
  token: string
  aiReady: boolean
}) {
  const { t } = useTranslation("curriculum")
  const confirmation = useActionConfirmation()
  const cache = useQueryClient()
  const [planId, setPlanId] = useState<string>()
  const [groupId, setGroupId] = useState("")
  const [text, setText] = useState("")
  const [revision, setRevision] = useState(0)
  const resultSchema = z.object({
    id: z.guid(),
    revision: z.number(),
    status: z.string(),
  })
  const groups = useQuery({
    queryKey: ["my-groups", institution, token],
    queryFn: () => api(
      `/institutions/${institution}/my-groups`, token, z.array(z.object({ id: z.guid(), code: z.string() }))
    ),
  })
  const plans = useQuery({
    queryKey: ["lesson-plans", institution],
    queryFn: () =>
      api(`${root(institution)}/plans`, token, z.array(resultSchema)),
  })
  const history = useQuery({
    queryKey: ["lesson-plan", planId],
    enabled: !!planId,
    queryFn: () =>
      api(
        `${root(institution)}/plans/${planId}/revisions`,
        token,
        z.array(
          z.object({
            revision: z.number(),
            content: answerSchema,
            created_at: z.string(),
          })
        )
      ),
  })
  const generate = useMutation({
    mutationFn: (data: unknown) =>
      send(`${root(institution)}/plans`, token, resultSchema, data),
    onSuccess: async (item) => {
      setPlanId(item.id)
      await cache.invalidateQueries({ queryKey: ["lesson-plans", institution] })
    },
  })
  const save = useMutation({
    mutationFn: (approve: boolean) =>
      send(
        `${root(institution)}/plans/${planId}`,
        token,
        resultSchema,
        { revision, text, approve },
        "PUT"
      ),
    onSuccess: async () => {
      setRevision(0)
      await cache.invalidateQueries({ queryKey: ["lesson-plan", planId] })
      await cache.invalidateQueries({ queryKey: ["lesson-plans", institution] })
    },
  })
  return (
    <section className={panel}>
      <h2 className="text-lg font-medium">{t("plans")}</h2>
      <form
        className="flex flex-col gap-3"
        onSubmit={(event) => {
          event.preventDefault()
          const data = new FormData(event.currentTarget)
          const group = String(data.get("group"))
          if (!z.guid().safeParse(group).success) return
          generate.mutate({
            group_id: group,
            prompt: String(data.get("topic")),
            objectives: String(data.get("objectives")),
            strategies: String(data.get("strategies")),
            duration_minutes: Number(data.get("duration")),
          })
        }}
      >
        <label>
          {t("group")}
          <select className={input} name="group" required value={groupId} onChange={(event) => setGroupId(event.target.value)}>
            <option value="">{t("groupSelect")}</option>
            {groups.data?.map((group) => <option key={group.id} value={group.id}>{group.code}</option>)}
          </select>
        </label>
        <label>
          {t("topic")}
          <input
            className={input}
            name="topic"
            required
            minLength={3}
            maxLength={2000}
          />
        </label>
        <label>
          {t("objectives")}
          <textarea
            className={input}
            name="objectives"
            required
            minLength={2}
            maxLength={3000}
          />
        </label>
        <label>
          {t("strategies")}
          <textarea className={input} name="strategies" maxLength={3000} />
        </label>
        <label>
          {t("duration")}
          <input
            className={input}
            name="duration"
            type="number"
            defaultValue={40}
            min={1}
            max={480}
            required
          />
        </label>
        <PendingButton pending={generate.isPending}
          type="submit"
          disabled={!aiReady || !groupId || generate.isPending}
        >
          {t("generatePlan")}
        </PendingButton>
      </form>
      {groupId && <GroupReferences key={groupId} institution={institution} group={groupId} token={token} />}
      <label>
        {t("history")}
        <select
          className={input}
          value={planId ?? ""}
          onChange={(event) => {
            setPlanId(event.target.value || undefined)
            setRevision(0)
          }}
        >
          <option value="">{t("selectPlan")}</option>
          {plans.data?.map((plan) => (
            <option key={plan.id} value={plan.id}>
              {plan.id.slice(0, 8)} · v{plan.revision} · <StatusBadge status={plan.status}>{t(plan.status)}</StatusBadge>
            </option>
          ))}
        </select>
      </label>
      {groupId && <PlanApplications
        key={groupId} institution={institution} group={groupId} token={token}
        plan={plans.data?.find((item) => item.id === planId)}
      />}
      {history.data?.map((version) => (
        <details
          key={version.revision}
          open={version.revision === history.data[0]?.revision}
        >
          <summary>
            v{version.revision} ·{" "}
            {new Date(version.created_at).toLocaleString()}
          </summary>
          <AnswerView
            answer={version.content}
            institution={institution}
            token={token}
          />
          <Button
            variant="outline"
            onClick={() => {
              setText(version.content.answer)
              setRevision(history.data[0]!.revision)
            }}
          >
            {t("edit")}
          </Button>
        </details>
      ))}
      {!!revision && (
        <div className="flex flex-col gap-3">
          <label>
            {t("editPlan")}
            <textarea
              className={`${input} min-h-60`}
              maxLength={30000}
              value={text}
              onChange={(event) => setText(event.target.value)}
            />
          </label>
          <div className="flex flex-wrap gap-3">
            <PendingButton pending={save.isPending} pendingAction="saving"

              onClick={() => save.mutate(false)}
            >
              {t("save")}
            </PendingButton>
            <PendingButton pending={save.isPending} variant="success"

              onClick={() => {
                confirmation.ask(t("confirmPlan"), () => save.mutate(true), "success")
              }}
            >
              {t("approvePlan")}
            </PendingButton>
          </div>
        </div>
      )}
      {(generate.isError ||
        save.isError ||
        history.isError ||
        plans.isError ||
        groups.isError) && <p role="alert">{t("requestError")}</p>}
      {save.isSuccess && <p role="status">{t("saved")}</p>}
      {confirmation.dialog}
    </section>
  )
}
