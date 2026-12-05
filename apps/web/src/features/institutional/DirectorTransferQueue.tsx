import { PendingButton } from "../../components/PendingButton"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { z } from "zod"
import { Badge } from "@workspace/ui/components/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { useActionConfirmation } from "../../components/WorkspaceUI"
import { api } from "../../services/http"
import { directoryKey } from "./directory"

const transfers = z.array(z.object({
  id: z.guid(), institution_id: z.guid(), institution_name: z.string(), candidate_user_id: z.guid(),
  status: z.enum(["awaiting_acceptance", "awaiting_approval", "approved"]),
  reason: z.string(), action: z.enum(["accept", "approve", "execute"]).nullable(),
}))

export function DirectorTransferQueue({ userId }: { userId: string }) {
  const { t } = useTranslation()
  const cache = useQueryClient()
  const confirmation = useActionConfirmation()
  const queryKey = ["director-transfers", userId]
  const query = useQuery({
    queryKey,
    queryFn: ({ signal }) => api("/me/director-transfers", userId, transfers, { signal }),
  })
  const transition = useMutation({
    mutationFn: ({ id, action }: { id: string; action: NonNullable<z.infer<typeof transfers>[number]["action"]> }) =>
      api("/director-transfers/" + id + "/" + action, userId, z.object({ id: z.guid() }), { method: "POST" }),
    onSuccess: async () => {
      toast.success(t("saved"))
      await Promise.all([
        cache.invalidateQueries({ queryKey }),
        cache.invalidateQueries({ queryKey: directoryKey(userId) }),
        cache.invalidateQueries({ queryKey: ["my-context", userId] }),
        cache.invalidateQueries({ queryKey: ["institution-detail"] }),
      ])
    },
  })
  if (query.isError) return <p role="alert">{t("territorial.directorError")}</p>
  if (!query.data?.length) return null
  return <Card>
    <CardHeader><CardTitle><h2>{t("territorial.directorQueue")}</h2></CardTitle></CardHeader>
    <CardContent>
      <ul className="divide-y">
        {query.data.map(item => {
          const action = item.action
          return <li key={item.id} className="flex flex-wrap items-start justify-between gap-3 py-3">
            <div className="min-w-0 text-sm">
              <p className="font-medium">{item.institution_name} <Badge variant={item.status === "approved" ? "success" : "warning"}>{t("territorial.directorState." + item.status)}</Badge></p>
              <p className="break-words">{item.reason}</p>
              <p className="break-all text-muted-foreground">{t("candidateId")} {item.candidate_user_id}</p>
            </div>
            {action && <PendingButton pending={transition.isPending} variant="success" onClick={() => {
              transition.reset()
              confirmation.ask(t("territorial.directorConfirm", { institution: item.institution_name }), () => transition.mutate({ id: item.id, action }), "success")
            }}>{t("territorial.directorAction." + action)}</PendingButton>}
          </li>
        })}
      </ul>
      {transition.isError && <p role="alert" className="text-destructive">{t("requestError")}</p>}
      {confirmation.dialog}
    </CardContent>
  </Card>
}
