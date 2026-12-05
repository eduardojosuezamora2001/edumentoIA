import { PendingButton } from "../../components/PendingButton"
import { useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Input } from "@workspace/ui/components/input"
import { toast } from "sonner"
import { useActionConfirmation } from "../../components/WorkspaceUI"
import { api } from "../../services/http"
import { Choice } from "./CatalogScopeFields"
import { post } from "./catalog-contract"

type Option = { id: string; label: string }
type Section = Option & { program_id: string; level_id: string }
type Subject = Option & { program_id: string; level_id: string | null }

export function SectionAssignments({ institution, token, sections, subjects, teachers, campuses }: {
  institution: string; token: string; sections: Section[]; subjects: Subject[]; teachers: Option[]; campuses: Option[]
}) {
  const { t } = useTranslation("academic")
  const cache = useQueryClient()
  const confirmation = useActionConfirmation()
  const [sectionId, setSection] = useState("")
  const [selection, setSelection] = useState<string[]>([])
  const section = sections.find(item => item.id === sectionId)
  const available = subjects.filter(item => item.program_id === section?.program_id && item.level_id === section?.level_id)
  const assign = useMutation({
    mutationFn: (form: FormData) => api(
      `/institutions/${institution}/academic-catalog/section-assignments`, token,
      z.array(z.object({ group_id: z.guid(), assignment_id: z.guid() })),
      post({ section_id: sectionId, program_subject_ids: selection, membership_id: form.get("teacher"),
        campus_id: form.get("campus"), capacity: Number(form.get("capacity")), replace: form.has("replace") }),
    ),
    onSuccess: async () => {
      toast.success(t("saved"))
      setSelection([])
      await Promise.all(["weekly-schedule", "classrooms", "my-groups", "academic"].map(name =>
        cache.invalidateQueries({ queryKey: [name, institution] })))
    },
  })
  return <form className="grid gap-4 sm:grid-cols-2" onSubmit={event => {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    if (data.has("replace")) confirmation.ask(t("scheduleConfirmReplace"), () => assign.mutate(data))
    else assign.mutate(data)
  }}>
    <Choice name="section" label={t("sections")} value={sectionId} options={sections}
      onChange={value => { setSection(value); setSelection([]) }} />
    <Choice name="teacher" label={t("teacher")} options={teachers} />
    {section && <fieldset className="grid gap-2 rounded-md border p-3 sm:col-span-2">
      <legend className="px-1 font-medium">{t("subjects")}</legend>
      {available.length === 0 && <p>{t("scheduleNoSubjects")}</p>}
      {available.map(item => <label key={item.id} className="flex min-h-8 items-center gap-2">
        <input type="checkbox" checked={selection.includes(item.id)} onChange={event => {
          const checked = event.target.checked
          setSelection(prev => checked ? [...prev, item.id] : prev.filter(id => id !== item.id))
        }} />{item.label}
      </label>)}
    </fieldset>}
    <Choice name="campus" label={t("campuses")} options={campuses} />
    <label className="grid gap-1">{t("catalogInitialCapacity")}<Input name="capacity" type="number" min={1} defaultValue={40} required /></label>
    <label className="flex items-center gap-2 sm:col-span-2"><input type="checkbox" name="replace" />{t("scheduleReplace")}</label>
    <PendingButton pending={assign.isPending} type="submit" className="w-fit" disabled={!selection.length || selection.length > 30 || assign.isPending}>{t("catalogAssign")}</PendingButton>
    {assign.isError && <p role="alert">{t("requestError")}</p>}
    {confirmation.dialog}
  </form>
}
