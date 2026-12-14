import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { PendingButton } from "../../components/PendingButton"
import { api } from "../../services/http"
import { StudentRequestError } from "./AcademicRecord"

const summarySchema = z.object({
  status: z.enum(["idle", "insufficient", "queued", "running", "ready", "failed"]),
  result: z.object({
    overview: z.string(),
    evidence_years: z.array(z.number()),
    suggestions: z.array(z.string()),
    year_feedback: z.array(z.object({ year: z.number(), feedback: z.string() })),
    career_ideas: z.array(z.object({
      area: z.string(), reason: z.string(),
      evidence: z.array(z.object({ year: z.number(), subject: z.string() })),
    })),
  }).nullable(),
})

export function AcademicSummary({ base, token }: { base: string; token: string }) {
  const { t, i18n } = useTranslation("students")
  const cache = useQueryClient()
  const path = `${base}/my/academic-summary`
  const key = ["academic-summary", path, token]
  const summary = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => api(path, token, summarySchema, { signal }),
    refetchInterval: ({ state }) =>
      state.data?.status === "queued" || state.data?.status === "running" ? 3000 : false,
  })
  const generate = useMutation({
    mutationFn: () => api(path, token, summarySchema, {
      method: "POST",
      body: JSON.stringify({ language: i18n.resolvedLanguage === "en" ? "en" : "es-CR" }),
    }),
    onMutate: () => cache.cancelQueries({ queryKey: key }),
    onSuccess: data => cache.setQueryData(key, data),
  })
  const status = summary.data?.status
  const waiting = status === "queued" || status === "running"
  const result = summary.data?.result

  return <section className="grid gap-3 rounded-xl border bg-card p-4 sm:p-6" aria-labelledby="academic-summary">
    <h2 id="academic-summary" className="text-lg font-semibold">{t("academicSummary.title")}</h2>
    <p className="text-sm text-muted-foreground">{t("academicSummary.hint")}</p>
    {summary.isPending && <p role="status">{t("loading")}</p>}
    <StudentRequestError error={summary.error ?? generate.error} />
    {waiting && <p role="status">{t("academicSummary.working")}</p>}
    {status === "insufficient" && <p role="status">{t("academicSummary.insufficient")}</p>}
    {status === "failed" && <p role="alert">{t("academicSummary.failed")}</p>}
    {result && <>
      <section className="grid gap-2">
        <h3 className="font-semibold">{t("academicSummary.overview")}</h3>
        <p>{result.overview}</p>
      </section>
      <section className="grid gap-3 border-t pt-4">
        <h3 className="font-semibold">{t("academicSummary.byYear")}</h3>
        <ul className="grid gap-3 lg:grid-cols-2">
          {[...result.year_feedback].sort((a, b) => b.year - a.year).map(row => (
            <li key={row.year} className="grid gap-1 rounded-lg border bg-muted/30 p-4">
              <h4 className="font-semibold">{row.year}</h4>
              <p className="text-sm">{row.feedback}</p>
            </li>
          ))}
        </ul>
      </section>
      <section className="grid gap-3 border-t pt-4">
        <h3 className="font-semibold">{t("academicSummary.careers")}</h3>
        {!result.career_ideas.length ? <p className="text-sm text-muted-foreground">{t("academicSummary.noCareerEvidence")}</p>
          : <ul className="grid gap-3">
            {result.career_ideas.map((idea, index) => <li key={index} className="grid gap-1">
              <h4 className="font-medium">{idea.area}</h4>
              <p className="text-sm">{idea.reason}</p>
              <p className="text-sm text-muted-foreground">{idea.evidence.map(row => `${row.subject} (${row.year})`).join(" · ")}</p>
            </li>)}
          </ul>}
      </section>
      {!!result.suggestions.length && <section className="grid gap-2 border-t pt-4">
        <h3 className="font-semibold">{t("academicSummary.studyActions")}</h3>
        <ul className="grid list-disc gap-1 pl-5">
          {result.suggestions.map((item, index) => <li key={index}>{item}</li>)}
        </ul>
      </section>}
    </>}
    <PendingButton className="justify-self-start" type="button"
      pending={generate.isPending || waiting} disabled={summary.isPending || !!result}
      onClick={() => generate.mutate()}>{t("academicSummary.generate")}</PendingButton>
  </section>
}
