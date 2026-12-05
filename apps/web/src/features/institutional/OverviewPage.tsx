import { Card, CardContent, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { PageHeading } from "../../components/WorkspaceUI"
import { useState, type FormEvent } from "react"
import { useNavigate } from "react-router-dom"
import { Button } from "@workspace/ui/components/button"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { ContextScopes } from "./ContextScopes"
import { Notice } from "../../components/RequestFeedback"

const inputClass = "w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
const panelClass = "rounded-lg border border-border bg-card p-5"

function OpenScope() {
  const { t } = useTranslation(); const navigate = useNavigate(); const [kind,setKind]=useState("organization"); const [id,setId]=useState(""); const [invalid,setInvalid]=useState(false)
  function submit(e:FormEvent) { e.preventDefault(); if(!z.guid().safeParse(id).success){setInvalid(true);return};navigate(kind==="organization"?`/organizations/${id}`:`/institutions/${id}`) }
  return <form className="flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={submit}><label className="text-sm">{t("scopeType")}<select className={inputClass} value={kind} onChange={e=>setKind(e.target.value)}><option value="organization">{t("organization")}</option><option value="institution">{t("institution")}</option></select></label><label className="min-w-0 flex-1 text-sm">{t("scopeId")}<input className={inputClass} value={id} onChange={e=>{setId(e.target.value);setInvalid(false)}} placeholder="UUID" /></label><Button type="submit">{t("open")}</Button>{invalid && <Notice error>{t("invalidId")}</Notice>}</form>
}
export function OverviewPage() {
  const { t } = useTranslation()
  return <>
    <PageHeading title={t("overview")} description={t("workspaceDescription")} />
    <Card>
      <CardHeader><CardTitle>{t("myScopes")}</CardTitle></CardHeader>
      <CardContent><ContextScopes /></CardContent>
    </Card>
    <details className={panelClass}>
      <summary className="cursor-pointer font-medium">{t("openScope")}</summary>
      <div className="mt-4"><OpenScope /></div>
    </details>
  </>
}
