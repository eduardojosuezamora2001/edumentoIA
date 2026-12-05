import { PendingButton } from "../../components/PendingButton"
import { useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Input } from "@workspace/ui/components/input"
import { z } from "zod"
import { api } from "../../services/http"
import type { AcademicRecord } from "../academic/config"
import { previewSchema } from "./transfer"

const sectionSchema = z.object({ id: z.guid(), code: z.string(), name: z.string(), period_id: z.guid() })
const sectionLink = z.object({ group_id: z.guid(), required: z.boolean() })
const membershipSchema = z.object({
  id: z.guid(), section_id: z.guid(), period_id: z.guid(), started_at: z.string(),
  ended_at: z.string().nullable(), reason: z.string(),
})
const control = "min-h-11 w-full rounded-md border border-input bg-background px-3"

export function TransferSummary({ result }: { result: z.infer<typeof previewSchema> }) {
  const { t } = useTranslation("students")
  return (
    <>
      <p role="status">{t("sectionPreview", {
        kept: result.kept.length, added: result.added.length, closed: result.closed.length,
      })}</p>
      {result.conflicts.map((conflict) => <p role="alert" key={conflict}>{t(`section_conflict_${conflict}`)}</p>)}
    </>
  )
}

export function StudentSections({ institution, record, token, groups = [] }: {
  institution: string
  record: string
  token: string
  groups?: AcademicRecord[]
}) {
  const { t } = useTranslation("students")
  const cache = useQueryClient()
  const [sectionId, setSectionId] = useState("")
  const [reason, setReason] = useState("")
  const [choices, setChoices] = useState<string[]>([])
  const base = `/institutions/${institution}`
  const path = `${base}/students/${record}/sections`
  const memberships = useQuery({
    queryKey: ["student-sections", institution, record, token],
    queryFn: () => api(path, token, z.array(membershipSchema)),
  })
  const sections = useQuery({
    queryKey: ["student-section-options", institution, token],
    queryFn: () => api(`${base}/academic/sections?status=active&limit=100`, token, z.array(sectionSchema)),
  })
  const links = useQuery({
    queryKey: ["section-links", institution, sectionId, token],
    enabled: !!sectionId,
    queryFn: () => api(
      `${base}/academic/section-groups?section_id=${sectionId}&limit=100`, token, z.array(sectionLink)
    ),
  })
  const target = sections.data?.find((section) => section.id === sectionId)
  const prior = memberships.data?.find((row) => !row.ended_at && row.period_id === target?.period_id)
  const body = {
    section_id: sectionId,
    reason: reason.trim(),
    optional_groups: links.data?.filter((item) => !item.required && choices.includes(item.group_id)).map((item) => item.group_id) ?? [],
    excluded_groups: links.data?.filter((item) => item.required && choices.includes(item.group_id)).map((item) => item.group_id) ?? [],
    ...(prior ? { previous_id: prior.id } : {}),
  }
  const preview = useMutation({
    mutationFn: () => api(`${path}/transfer/preview`, token, previewSchema, {
      method: "POST", body: JSON.stringify(body),
    }),
  })
  const save = useMutation({
    mutationFn: () => api(prior ? `${path}/transfer` : path, token, membershipSchema, {
      method: "POST", body: JSON.stringify(body),
    }),
    onSuccess: async () => {
      preview.reset()
      setSectionId("")
      setChoices([])
      setReason("")
      await Promise.all([
        cache.invalidateQueries({ queryKey: ["student-sections", institution, record] }),
        cache.invalidateQueries({ queryKey: ["student-enrollments", institution, record] }),
        cache.invalidateQueries({ queryKey: ["student-history", institution, record] }),
      ])
    },
  })
  const canSave = !!target && memberships.isSuccess && links.isSuccess && reason.trim().length >= 3 && target.id !== prior?.section_id
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canSave) return
    if (prior) preview.mutate()
    else save.mutate()
  }
  return (
    <section className="flex flex-col gap-4 rounded-lg border border-border bg-card p-5">
      <h2 className="text-lg font-medium">{t("sectionMemberships")}</h2>
      <form onSubmit={submit} className="grid items-end gap-3 sm:grid-cols-2">
        <label className="text-sm">
          {t("destinationSection")}
          <select className={control} value={sectionId} required disabled={preview.isPending || save.isPending}
            onChange={(event) => { setSectionId(event.target.value); setChoices([]); preview.reset(); save.reset() }}>
            <option value="">{t("selectSection")}</option>
            {sections.data?.map((section) => <option key={section.id} value={section.id}>{section.code} · {section.name}</option>)}
          </select>
        </label>
        <label className="text-sm">
          {t("changeReason")}
          <Input value={reason} required minLength={3} maxLength={500} disabled={preview.isPending || save.isPending}
            onChange={(event) => { setReason(event.target.value); preview.reset(); save.reset() }} />
        </label>
        {links.data?.length ? (
          <fieldset className="flex flex-col gap-2 sm:col-span-2" disabled={preview.isPending || save.isPending}>
            <legend className="text-sm">{t("sectionGroupChoices")}</legend>
            {links.data.map((item) => (
              <label key={item.group_id} className="flex min-h-10 items-center gap-2 text-sm">
                <input type="checkbox" checked={choices.includes(item.group_id)} onChange={(event) => {
                  setChoices((previous) => event.target.checked
                    ? [...previous, item.group_id]
                    : previous.filter((id) => id !== item.group_id))
                  preview.reset()
                  save.reset()
                }}/>
                {t(item.required ? "excludeSectionGroup" : "includeSectionGroup", {
                  group: String(groups.find((group) => group.id === item.group_id)?.code ?? item.group_id),
                })}
              </label>
            ))}
          </fieldset>
        ) : null}
        <PendingButton pending={preview.isPending} pendingAction="checking" type="submit" className="w-fit" disabled={!canSave || preview.isPending || save.isPending}>
          {t(prior ? "previewSectionTransfer" : "assignSection")}
        </PendingButton>
      </form>
      {(memberships.isPending || sections.isPending || links.isFetching) && <p role="status">{t("loading")}</p>}
      {(memberships.isError || sections.isError || links.isError || preview.isError || save.isError) && <p role="alert">{t("requestError")}</p>}
      {save.isSuccess && <p role="status">{t("sectionSaved")}</p>}
      {preview.data && (
        <div className="flex flex-col gap-2">
          <TransferSummary result={preview.data} />
          <PendingButton pending={save.isPending} type="button" className="w-fit" disabled={!!preview.data.conflicts.length || save.isPending}
            onClick={() => save.mutate()}>{t("confirmSectionTransfer")}</PendingButton>
        </div>
      )}
      {memberships.data?.length === 0 && <p role="status">{t("emptySections")}</p>}
      {!!memberships.data?.length && <ul className="divide-y divide-border">
        {memberships.data.map((item) => <li className="py-2 text-sm" key={item.id}>
          {sections.data?.find((section) => section.id === item.section_id)?.name ?? item.section_id}
          {" · "}{new Date(item.started_at).toLocaleDateString()}
          {item.ended_at ? ` – ${new Date(item.ended_at).toLocaleDateString()}` : ` · ${t("status_active")}`}
          <p className="text-muted-foreground">{item.reason}</p>
        </li>)}
      </ul>}
    </section>
  )
}
