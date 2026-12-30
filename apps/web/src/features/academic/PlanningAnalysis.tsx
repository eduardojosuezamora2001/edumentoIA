import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Card, CardContent, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { Button } from "@workspace/ui/components/button"
import { ApiError, api } from "../../services/http"
import { catalogRegulation, planningIndexPending } from "./catalog-contract"

const analysisSchema = z.object({
  regulation: catalogRegulation.nullable(),
  summaries: z.record(z.string(), z.array(z.string())),
  summary_status: z.enum(["pending", "ready", "failed"]).nullish(),
})

export function PlanningAnalysis({ endpoint, token, canPublish }: { endpoint: string; token: string; canPublish: boolean }) {
  const { t } = useTranslation("academic")
  const cache = useQueryClient()
  const key = ["catalog-planning-analysis", endpoint, token]
  const analysis = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => api(`${endpoint}/analysis`, token, analysisSchema, { signal }),
    refetchInterval: query => planningIndexPending(query.state.data?.regulation?.index_status)
      || query.state.data?.summary_status === "pending" ? 5000 : false,
  })
  const queue = useMutation({
    mutationFn: (version: string) => api(`${endpoint}/${version}/analysis`, token, catalogRegulation, { method: "POST" }),
    onSuccess: regulation => {
      cache.setQueryData(key, { regulation, summaries: {}, summary_status: regulation.index_status === "ready" ? "pending" : null })
      return Promise.all([
        cache.invalidateQueries({ queryKey: key }),
        cache.invalidateQueries({ queryKey: ["catalog-regulations", endpoint, token] }),
        cache.invalidateQueries({ queryKey: ["catalog-classroom-reference"] }),
      ])
    },
    onError: error => {
      if (error instanceof ApiError && error.status === 409) void analysis.refetch()
    },
  })
  const open = useMutation({
    mutationFn: (version: string) => api(`${endpoint}/${version}/source`, token, z.object({ url: z.url() })),
    onSuccess: ({ url }) => window.open(url, "_blank", "noopener,noreferrer"),
  })
  if (analysis.isPending) return <p role="status">{t("loading")}</p>
  if (analysis.isError) return <div className="grid justify-items-start gap-2">
    <p role="alert" className="text-destructive">{t("planningAnalysis.loadError")}</p>
    <Button type="button" variant="outline" onClick={() => void analysis.refetch()} disabled={analysis.isFetching}>{t("catalogPlanningRetry")}</Button>
  </div>
  const { regulation, summaries, summary_status } = analysis.data
  if (!regulation) return <p role="status" className="rounded-lg border bg-muted/30 p-4 text-sm">{t("planningAnalysis.noPlanning")}</p>
  const canQueue = canPublish && (summary_status === "ready" || summary_status === "failed"
    || ["deferred", "failed", "needs_review"].includes(regulation.index_status))
  const processing = queue.isPending || planningIndexPending(regulation.index_status) || summary_status === "pending"
  const processingLabel = planningIndexPending(regulation.index_status)
    ? t(`planningIndex.${regulation.index_status}`)
    : summary_status === "pending" ? t("planningAnalysis.summaryPending") : t("loading")

  return <section className="grid gap-4">
    <div className="grid gap-2 rounded-lg border p-4">
      <p className="text-sm text-muted-foreground">{t("planningAnalysis.document")}</p>
      <p className="font-medium">{regulation.title} · v{regulation.number}</p>
      <p className="text-sm text-muted-foreground">{t("planningAnalysis.description")}</p>
      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="outline" size="sm" disabled={open.isPending} onClick={() => open.mutate(regulation.id)}>
          {t("catalogOpenPlanning")}
        </Button>
        {canQueue && <Button type="button" size="sm" disabled={queue.isPending} onClick={() => queue.mutate(regulation.id)}>
          {t(summary_status === "ready" ? "planningAnalysis.regenerate"
            : regulation.index_status === "deferred" ? "planningAnalysis.start" : "planningAnalysis.retry")}
        </Button>}
      </div>
      {processing ? (
        <p role="status" className="flex items-center gap-2 text-sm">
          <span aria-hidden="true" className="size-4 shrink-0 rounded-full border-2 border-primary border-r-transparent motion-safe:animate-spin" />
          {processingLabel}
        </p>
      ) : regulation.index_status !== "ready" && (
        <p role="status" className="text-sm">{t(`planningIndex.${regulation.index_status}`)}</p>
      )}
      {queue.isError && <p role="alert" className="text-sm text-destructive">{t("planningAnalysis.queueError")}</p>}
      {summary_status === "failed" && <p role="alert" className="text-sm text-destructive">{t("planningAnalysis.summaryFailed")}</p>}
      {open.isError && <p role="alert" className="text-sm text-destructive">{t("catalogPlanningOpenError")}</p>}
    </div>
    {Object.entries(summaries).map(([grade, topics]) => <Card key={grade}>
      <CardHeader>
        <CardTitle>{Number(grade) > 0 ? t("catalogGradeName", { grade: Number(grade) }) : t("planningAnalysis.general")}</CardTitle>
      </CardHeader>
      <CardContent>
        <ul className="list-disc space-y-2 ps-5 text-sm">
          {[...new Set(topics)].map(topic => <li key={topic} className="break-words">{topic}</li>)}
        </ul>
      </CardContent>
    </Card>)}
  </section>
}
