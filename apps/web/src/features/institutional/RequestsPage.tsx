import { PendingButton } from "../../components/PendingButton"
import { PageHeading } from "../../components/WorkspaceUI"
import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { DirectorTransferQueue } from "./DirectorTransferQueue"
import { useAuth } from "../auth/provider"
import { api, ApiError } from "../../services/http"
import { requestSchema } from "../../services/institutional"
import { Failure, Notice } from "../../components/RequestFeedback"

const inputClass = "w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
const panelClass = "rounded-lg border border-border bg-card p-5"

export function RequestsPage() {
  const {t}=useTranslation(); const {session}=useAuth(); const qc=useQueryClient(); const [name,setName]=useState(""); const [evidence,setEvidence]=useState(""); const [type,setType]=useState<"PRIVATE"|"OTHER">("PRIVATE")
  const pending=useQuery({queryKey:["requests",session?.user.id],queryFn:()=>api("/organization-requests",session!.user.id,z.array(requestSchema))})
  const create=useMutation({mutationFn:()=>api("/organization-requests",session!.user.id,z.object({id:z.guid(),status:z.string()}),{method:"POST",body:JSON.stringify({proposed_name:name,organization_type:type,evidence_ref:evidence})}),onSuccess:()=>{setName("");setEvidence("");void qc.invalidateQueries({queryKey:["requests",session?.user.id]})}})
  return <>
    <PageHeading title={t("requests")} />
    <DirectorTransferQueue userId={session!.user.id} />
    <section className={panelClass}><h2 className="mb-4 text-lg font-medium">{t("requestOrganization")}</h2><form className="grid gap-4 sm:grid-cols-2" onSubmit={e=>{e.preventDefault();create.mutate()}}><label className="text-sm">{t("name")}<input className={inputClass} value={name} minLength={2} maxLength={200} onChange={e=>setName(e.target.value)} required /></label><label className="text-sm">{t("type")}<select className={inputClass} value={type} onChange={e=>setType(e.target.value as "PRIVATE"|"OTHER")}><option value="PRIVATE">{t("private")}</option><option value="OTHER">{t("other")}</option></select></label><label className="text-sm sm:col-span-2">{t("evidence")}<input className={inputClass} value={evidence} minLength={3} maxLength={1000} onChange={e=>setEvidence(e.target.value)} required /></label><PendingButton type="submit" pending={create.isPending} pendingAction="sending" className="w-fit">{t("submit")}</PendingButton></form><Failure error={create.error}/>{create.isSuccess && <Notice>{t("saved")}</Notice>}</section>
    <section className={panelClass}><h2 className="mb-4 text-lg font-medium">{t("pendingRequests")}</h2>{pending.isPending?<Notice>{t("loading")}</Notice>:pending.error instanceof ApiError && pending.error.status===403?<Notice>{t("reviewerOnly")}</Notice>:pending.isError?<Failure error={pending.error}/>:pending.data?.length?<ul className="divide-y divide-border">{pending.data.map(r=><li className="flex justify-between gap-3 py-3" key={r.id}><span>{r.proposed_name}</span><span className="text-sm text-muted-foreground">{r.organization_type}</span></li>)}</ul>:<Notice>{t("empty")}</Notice>}</section>
  </>
}
