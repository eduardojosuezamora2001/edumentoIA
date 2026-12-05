import { PendingButton } from "../../components/PendingButton"
import { StatusBadge } from "../../components/StatusBadge"
import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { read, recommendationSchema, root, versionSchema, write, type Recommendation } from "../../services/insights"

const control = "min-h-11 rounded-md border border-input bg-background px-3 py-2 text-foreground"

function RecommendationRow({ institution, token, item, onUpdated }: { institution: string; token: string; item: Recommendation; onUpdated: () => void }) {
  const { t } = useTranslation("insights")
  const [note, setNote] = useState("")
  const review = useMutation({
    mutationFn: (decision: "accepted" | "dismissed") => write(`${root(institution)}/recommendations/${item.id}/review`, token, recommendationSchema, { decision, note }),
    onSuccess: () => { setNote(""); onUpdated() },
  })
  return <li className="border-t border-border py-4">
    <div className="flex flex-wrap justify-between gap-2"><p className="font-medium">{new Date(item.created_at).toLocaleString()} · {t(`job_${item.status}`)}</p><span className="text-sm text-muted-foreground"><StatusBadge status={item.review_status}>{t(`review_${item.review_status}`)}</StatusBadge></span></div>
    {item.error_code && <p role="alert" className="mt-2 text-sm text-destructive">{t("generationFailed")}: {item.error_code}</p>}
    {item.status === "ready" && <>
      <p className="mt-2 text-sm text-muted-foreground">{t("recommendationNotice")}</p>
      {item.result.suggestions?.length ? <ul className="mt-3 flex flex-col gap-3">{item.result.suggestions.map((suggestion, index) => <li key={`${item.id}-${index}`} className="rounded-md border border-border p-3"><p className="font-medium">{suggestion.title}</p><p className="mt-1 text-sm">{suggestion.proposed_action}</p><p className="mt-1 text-sm text-muted-foreground">{suggestion.rationale}</p><p className="mt-1 text-xs text-muted-foreground">{t("objectiveIndex")}: {suggestion.objective_index + 1}</p></li>)}</ul> : <p className="mt-2 text-sm text-muted-foreground">{t("emptySuggestions")}</p>}
      {item.review_status === "pending" && <div className="mt-4 flex flex-col gap-2"><label className="text-sm">{t("reviewNote")}<textarea className={`${control} mt-1 w-full`} minLength={5} maxLength={1000} value={note} onChange={(event) => setNote(event.target.value)} /></label><div className="flex flex-wrap gap-2"><PendingButton pending={review.isPending} variant="success" disabled={note.trim().length < 5 || review.isPending} onClick={() => review.mutate("accepted")}>{t("acceptSuggestion")}</PendingButton><PendingButton pending={review.isPending} variant="destructive" disabled={note.trim().length < 5 || review.isPending} onClick={() => review.mutate("dismissed")}>{t("dismissSuggestion")}</PendingButton></div>{review.isError && <p role="alert" className="text-destructive">{t("requestError")}</p>}</div>}
      {item.review_note && <p className="mt-3 text-sm">{t("reviewNote")}: {item.review_note}</p>}
    </>}
  </li>
}

export function RecommendationsPanel({ institution, group, token }: { institution: string; group: string; token: string }) {
  const { t, i18n } = useTranslation("insights")
  const qc = useQueryClient()
  const [version, setVersion] = useState("")
  const base = root(institution)
  const versions = useQuery({ queryKey: ["coverage-versions", institution, group], queryFn: () => read(`${base}/coverage/groups/${group}/versions`, token, z.array(versionSchema)) })
  const jobs = useQuery({
    queryKey: ["recommendations", institution, group],
    queryFn: () => read(`${base}/recommendations/groups/${group}`, token, z.array(recommendationSchema)),
    refetchInterval: (query) => query.state.data?.some((item) => item.status === "queued" || item.status === "running") ? 3000 : false,
  })
  const create = useMutation({
    mutationFn: () => write(`${base}/recommendations/groups/${group}`, token, recommendationSchema, { version_id: version, request_id: crypto.randomUUID(), language: i18n.language === "en" ? "en" : "es-CR" }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["recommendations", institution, group] }),
  })
  return <section className="rounded-lg border border-border p-4" aria-labelledby="recommendations-heading">
    <h2 id="recommendations-heading" className="text-xl font-semibold">{t("recommendationsTitle")}</h2><p className="mt-1 text-sm text-muted-foreground">{t("recommendationsDescription")}</p>
    <div className="mt-4 flex flex-wrap items-end gap-3"><label className="flex min-w-60 flex-1 flex-col gap-1 text-sm">{t("publishedCurriculum")}<select className={control} value={version} onChange={(event) => setVersion(event.target.value)}><option value="">{t("selectSource")}</option>{versions.data?.map((item) => <option key={item.id} value={item.id}>{item.title}</option>)}</select></label><PendingButton pending={create.isPending} pendingAction="sending" disabled={!version || create.isPending} onClick={() => create.mutate()}>{t("requestSuggestions")}</PendingButton></div>
    {versions.isError && <p role="alert" className="mt-3">{t("requestError")}</p>}
    {create.isError && <p role="alert" className="mt-3 text-destructive">{t("requestError")}</p>}
    {create.isSuccess && <p role="status" className="mt-3">{t("requestQueued")}</p>}
    {jobs.isPending ? <p role="status" className="mt-4">{t("loading")}</p> : jobs.isError ? <p role="alert" className="mt-4">{t("requestError")}</p> : jobs.data?.length ? <ul className="mt-4">{jobs.data.map((item) => <RecommendationRow key={item.id} institution={institution} token={token} item={item} onUpdated={() => void qc.invalidateQueries({ queryKey: ["recommendations", institution, group] })} />)}</ul> : <p className="mt-4 text-sm text-muted-foreground">{t("emptyRecommendations")}</p>}
  </section>
}
