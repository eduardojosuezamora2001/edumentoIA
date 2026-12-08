import { useState } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { PendingButton } from "../../components/PendingButton"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { z } from "zod"
import { catalogItem, catalogRegulation, catalogSource } from "../academic/catalog-contract"
import { api } from "../../services/http"
import { groupReferences, openSource } from "../../services/curriculum"

export function GroupReferences({ institution, group, token, officialOnly = false }: {
  institution: string
  group: string
  officialOnly?: boolean
  token: string
}) {
  const { t } = useTranslation("curriculum")
  const [error, setError] = useState(false)
  const references = useQuery({
    queryKey: ["curriculum-references", institution, group, token],
    enabled: !officialOnly,
    queryFn: () => groupReferences(institution, group, token),
  })
  const path = `/institutions/${institution}/academic-catalog/classrooms/${group}/reference`
  const organization = useQuery({
    queryKey: ["catalog-classroom-reference", institution, group, token],
    queryFn: () => api(path, token, z.object({
      provisioned: z.boolean(),
      reference: catalogSource.nullable(),
      regulation: catalogRegulation.nullish(),
      catalog_item: catalogItem.nullish(),
    })),
  })
  const regulation = organization.data?.regulation
  const item = organization.data?.catalog_item
  const download = useMutation({
    mutationFn: async () => {
      const result = await api(path + "/source", token, z.object({ url: z.url() }))
      const url = new URL(result.url)
      const filename = (item?.code || regulation?.title || "planeamiento").replace(/[^\p{L}\p{N}._-]/gu, "-")
      url.searchParams.set("download", filename + ".pdf")
      return url.href
    },
    onSuccess: url => {
      const link = document.createElement("a")
      link.href = url
      link.rel = "noreferrer"
      document.body.append(link)
      link.click()
      link.remove()
    },
  })
  const published = regulation ?? (officialOnly ? null : organization.data?.reference)
  const heading = t(officialOnly ? "mepPlanning" : "groupReferences")
  return (
    <section className="flex flex-col gap-3" aria-label={heading}>
      <h3 className="font-medium">{heading}</h3>
      {(organization.isPending || (!officialOnly && references.isPending)) && <p role="status">{t("loading")}</p>}
      {((!officialOnly && references.isError) || organization.isError || error || download.isError) && <p role="alert">{t("requestError")}</p>}
      {!officialOnly && references.data?.length === 0 && organization.data?.provisioned === false && <p role="status">{t("emptyReferences")}</p>}
      {officialOnly && organization.isSuccess && !regulation && <p role="status">{t("academic:catalogNoPlanning")}</p>}
      {officialOnly && (item || regulation) && (
        <div className="grid min-w-0 gap-4 rounded-lg border bg-card p-4 sm:p-5">
          {item && <>
            <h4 className="break-words font-semibold">{item.name}</h4>
            <dl className="grid grid-cols-2 gap-4 text-sm lg:grid-cols-4">
              <PlanningDatum label={t("academic:code")} value={item.code} />
              <PlanningDatum label={t("academic:kind")} value={t("academic:catalogKind_" + item.kind, { defaultValue: item.kind })} />
              <PlanningDatum label={t("academic:catalogCycle")} value={item.cycle_code
                ? t("academic:catalogCycle_" + item.cycle_code, { defaultValue: item.cycle_code })
                : t("academic:catalogNoCycle")} />
              <PlanningDatum label={t("academic:catalogGrade")} value={item.grade_position
                ? t("academic:catalogGradeName", { grade: item.grade_position })
                : item.cycle_code ? t("academic:catalogWholeCycle") : "—"} />
            </dl>
          </>}
          {regulation && <div className="flex min-w-0 flex-wrap items-end justify-between gap-3 border-t pt-4">
            <div className="grid min-w-0 gap-1 text-sm">
              <dl><PlanningDatum label={t("academic:catalogEvidence")} value={regulation.evidence_ref} /></dl>
              <p className="text-muted-foreground">PDF · v{regulation.number}</p>
            </div>
            <PendingButton pending={download.isPending} variant="outline" type="button" onClick={() => download.mutate()}>
              {t("academic:catalogDownloadPlanning")}
            </PendingButton>
          </div>}
        </div>
      )}
      {!officialOnly && organization.data?.provisioned && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3">
          <div>
            <p className="font-medium">{t(officialOnly ? "academic:catalogPlanning" : regulation ? "academic:catalogRegulation" : "academic:catalogPublishedPlan")}</p>
            {regulation && <p className="break-words text-sm text-muted-foreground">{regulation.evidence_ref}</p>}
            <p className="text-sm text-muted-foreground">{published ? `${published.title} · v${published.number}` : t("academic:catalogPlanPending")}</p>
          </div>
          {published && <Button variant="outline" onClick={() => {
            setError(false)
            void api(`${path}/source`, token, z.object({ url: z.url() }))
              .then(result => window.open(result.url, "_blank", "noopener,noreferrer"))
              .catch(() => setError(true))
          }}>{t("openSource")}</Button>}
        </div>
      )}
      {!officialOnly && !!references.data?.length && (
        <ul className="divide-y divide-border">
          {references.data.map((item) => (
            <li className="flex flex-wrap items-center justify-between gap-2 py-3" key={item.edition_id + item.version_id}>
              <div className="min-w-0">
                <p className="break-words font-medium">{item.document_title}</p>
                <p className="text-sm text-muted-foreground">{t(item.kind)} · v{item.version_number} · {item.provenance}</p>
                <p className="text-sm text-muted-foreground">{item.license}</p>
              </div>
              <Button variant="outline" onClick={() => {
                setError(false)
                void openSource(institution, token, item.version_id).catch(() => setError(true))
              }}>
                {t("openSource")}
              </Button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function PlanningDatum({ label, value }: { label: string; value: string }) {
  return <div className="min-w-0">
    <dt className="text-muted-foreground">{label}</dt>
    <dd className="font-medium [overflow-wrap:anywhere]">{value}</dd>
  </div>
}
