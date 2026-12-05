import { PendingButton } from "../../components/PendingButton"
import { useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Input } from "@workspace/ui/components/input"
import { z } from "zod"
import { api } from "../../services/http"
import type { AcademicRecord } from "../academic/config"
import { TransferSummary } from "./StudentSections"
import { previewSchema } from "./transfer"

export function GroupTransfer({ institution, record, token, enrollment, choices, onDone }: {
  institution: string
  record: string
  token: string
  enrollment: string
  choices: AcademicRecord[]
  onDone: () => void
}) {
  const { t } = useTranslation("students")
  const cache = useQueryClient()
  const [group, setGroup] = useState("")
  const [reason, setReason] = useState("")
  const path = `/institutions/${institution}/enrollments/${enrollment}/transfer`
  const request = { method: "POST", body: JSON.stringify({ group_id: group, reason: reason.trim() }) }
  const preview = useMutation({
    mutationFn: () => api(`${path}/preview`, token, previewSchema, request),
  })
  const confirm = useMutation({
    mutationFn: () => api(path, token, z.object({ destination_id: z.guid() }), request),
    onSuccess: async () => {
      await Promise.all([
        cache.invalidateQueries({ queryKey: ["student-enrollments", institution, record] }),
        cache.invalidateQueries({ queryKey: ["student-history", institution, record] }),
      ])
      onDone()
    },
  })
  const busy = preview.isPending || confirm.isPending
  return (
    <form className="flex flex-col gap-3 rounded-md border border-border p-4" onSubmit={(event) => {
      event.preventDefault()
      if (group && reason.trim().length >= 3) preview.mutate()
    }}>
      <label className="text-sm">{t("destinationGroup")}
        <select className="min-h-11 w-full rounded-md border border-input bg-background px-3"
          value={group} required disabled={busy} onChange={(event) => { setGroup(event.target.value); preview.reset() }}>
          <option value="">{t("selectGroup")}</option>
          {choices.map((item) => <option key={item.id} value={item.id}>{String(item.code ?? item.id)}</option>)}
        </select>
      </label>
      <label className="text-sm">{t("changeReason")}
        <Input value={reason} minLength={3} maxLength={500} required disabled={busy}
          onChange={(event) => { setReason(event.target.value); preview.reset() }} />
      </label>
      <PendingButton pending={preview.isPending} pendingAction="checking" type="submit" className="w-fit" disabled={busy || !group || reason.trim().length < 3}>{t("previewSectionTransfer")}</PendingButton>
      {preview.data && <>
        <TransferSummary result={preview.data} />
        <PendingButton pending={confirm.isPending} type="button" className="w-fit" disabled={busy || !!preview.data.conflicts.length}
          onClick={() => confirm.mutate()}>{t("confirmSectionTransfer")}</PendingButton>
      </>}
      {(preview.isError || confirm.isError) && <p role="alert">{t("requestError")}</p>}
    </form>
  )
}
