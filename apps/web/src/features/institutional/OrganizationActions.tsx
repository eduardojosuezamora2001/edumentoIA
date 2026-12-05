import { PendingButton } from "../../components/PendingButton"
import { useState, type FormEvent } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { useAuth } from "../auth/provider"
import { api, ApiError } from "../../services/http"
import { institutionSchema, type Institution } from "../../services/institutional"

const field = "w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
export function OrganizationActions({ institution }: { institution: Institution }) {
  const { t } = useTranslation(); const { session } = useAuth(); const qc = useQueryClient()
  const [candidate, setCandidate] = useState(""); const [reason, setReason] = useState("")
  const [action, setAction] = useState<"director" | "suspend" | "reactivate" | "archive">("director")
  const [message, setMessage] = useState("")
  const mutation = useMutation({
    mutationFn: () => {
      const body = action === "director" ? { candidate_user_id: z.guid().parse(candidate), reason } : { reason }
      const schema = action === "director" ? z.object({ id:z.guid(), status:z.string() }) : institutionSchema
      const path = action === "director" ? `/institutions/${institution.id}/director-transfers` : `/institutions/${institution.id}/${action}`
      return api(path, session!.user.id, schema, { method:"POST", body:JSON.stringify(body) })
    },
    onSuccess: data => { setMessage(action === "director" ? `${t("transferCreated")} ${data.id}` : t("saved")); setReason(""); setCandidate(""); void qc.invalidateQueries({queryKey:["institutions",session?.user.id,institution.governing_organization_id]}); void qc.invalidateQueries({queryKey:["institution-directory",session?.user.id]}) },
  })
  function submit(e: FormEvent) { e.preventDefault(); setMessage(""); mutation.mutate() }
  return <details className="mt-2 text-sm"><summary className="cursor-pointer underline">{t("authorizedActions")}</summary><form onSubmit={submit} className="mt-3 flex max-w-md flex-col gap-3">
    <label>{t("action")}<select className={field} value={action} onChange={e=>setAction(e.target.value as typeof action)}><option value="director">{t("requestDirector")}</option>{institution.status==="active" && <option value="suspend">{t("suspend")}</option>}{institution.status==="suspended" && <option value="reactivate">{t("reactivate")}</option>}{["active","suspended"].includes(institution.status) && <option value="archive">{t("archive")}</option>}</select></label>
    {action==="director" && <label>{t("candidateId")}<input className={field} value={candidate} onChange={e=>setCandidate(e.target.value)} required /></label>}
    <label>{t("reason")}<input className={field} minLength={5} maxLength={1000} value={reason} onChange={e=>setReason(e.target.value)} required /></label>
    <PendingButton type="submit" pending={mutation.isPending} pendingAction="sending" className="w-fit">{t("submit")}</PendingButton>
    {mutation.error && <p role="alert" className="text-destructive">{mutation.error instanceof ApiError && mutation.error.status===403 ? t("forbidden") : t("requestError")}</p>}{message && <p role="status" className="break-all">{message}</p>}
  </form></details>
}
