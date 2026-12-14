import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@workspace/ui/components/dialog"
import { PendingButton } from "../../components/PendingButton"
import { api, ApiError } from "../../services/http"
import { Choice } from "./CatalogScopeFields"
import { allOptions } from "./classroom-setup-options"
import { ClosedSectionHistory } from "./ClosedSectionHistory"

export function SchoolYearClosure({ institution, token }: { institution: string; token: string }) {
  const { t } = useTranslation("academic")
  const cache = useQueryClient()
  const [year, setYear] = useState("")
  const [confirming, setConfirming] = useState(false)
  const base = `/institutions/${institution}`
  const access = useQuery({
    queryKey: ["school-year-access", institution, token],
    queryFn: () => api(`${base}/academic/capabilities`, token,
      z.object({ manage: z.boolean(), close_year: z.boolean() })),
  })
  const periods = useQuery({
    queryKey: ["school-year-periods", institution, token],
    enabled: access.data?.close_year === true,
    queryFn: () => allOptions(institution, "periods", token),
  })
  const years = [...new Set((periods.data ?? []).flatMap(period =>
    period.status === "active" && period.starts_on ? [period.starts_on.slice(0, 4)] : []
  ))].sort().reverse()
  const closure = useMutation({
    mutationFn: (value: string) =>
      api(`${base}/school-years/${value}/close`, token, z.undefined(), { method: "POST" }),
    onSuccess: async () => {
      setConfirming(false)
      setYear("")
      await cache.invalidateQueries()
    },
  })
  if (access.isPending) return <p role="status">{t("loading")}</p>
  if (access.isError || !access.data.manage) return <p role="alert">{t("requestError")}</p>
  return <div className="grid gap-6">
    {access.data.close_year && <section className="grid gap-3 rounded-lg border bg-card p-5">
      <h2 className="text-lg font-semibold">{t("closeSchoolYear")}</h2>
      <p className="text-sm text-muted-foreground">{t("closeSchoolYearHelp")}</p>
      {periods.isPending ? <p role="status">{t("loading")}</p>
        : periods.isError ? <p role="alert">{t("requestError")}</p>
        : years.length === 0 ? <p>{t("noActiveSchoolYears")}</p>
        : <div className="flex flex-wrap items-end gap-3">
          <Choice name="closureYear" label={t("schoolYearTab")} value={year}
            options={years.map(value => ({ id: value, label: value }))} onChange={setYear} />
          <Button type="button" variant="destructive" disabled={!years.includes(year)}
            onClick={() => { closure.reset(); setConfirming(true) }}>{t("closeSchoolYear")}</Button>
        </div>}
      {closure.isSuccess && <p role="status">{t("schoolYearClosed")}</p>}
      <Dialog open={confirming} onOpenChange={open => { if (!closure.isPending) setConfirming(open) }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("confirmSchoolYearClose", { year })}</DialogTitle>
            <DialogDescription>{t("closeSchoolYearHelp")}</DialogDescription>
          </DialogHeader>
          {closure.isError && <p role="alert" className="text-destructive">
            {closure.error instanceof ApiError && closure.error.status === 409
              ? t("schoolYearNotReady") : t("requestError")}
          </p>}
          <PendingButton pending={closure.isPending} type="button" variant="destructive"
            onClick={() => closure.mutate(year)}>{t("closeSchoolYear")}</PendingButton>
        </DialogContent>
      </Dialog>
    </section>}
    <ClosedSectionHistory institution={institution} token={token} />
  </div>
}
