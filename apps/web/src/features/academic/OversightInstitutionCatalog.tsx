import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { FieldGroup } from "@workspace/ui/components/field"
import { z } from "zod"
import { PendingButton } from "../../components/PendingButton"
import { api, ApiError } from "../../services/http"
import { Choice } from "./CatalogScopeFields"
import { catalogCycles, catalogItem, post, scopeGrades } from "./catalog-contract"
import { resourceOption, teachingOption } from "./classroom-setup-options"

const catalog = z.object({
  items: z.array(catalogItem),
  cycles: catalogCycles,
  programs: z.array(resourceOption),
  levels: z.array(resourceOption),
  subjects: z.array(resourceOption),
  adopted: z.array(teachingOption),
})

function choices(rows: z.infer<typeof resourceOption>[]) {
  return rows.map(row => ({ id: row.id, label: row.name ?? row.code ?? row.id }))
}

export function OversightInstitutionCatalog({ institution, organization, token }: {
  institution: string; organization: string; token: string
}) {
  const { t } = useTranslation("academic")
  const cache = useQueryClient()
  const path = `/organizations/${organization}/institutions/${institution}/academic-catalog`
  const key = ["oversight-institution-catalog", path, token]
  const [program, setProgram] = useState("")
  const [item, setItem] = useState("")
  const query = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => api(path, token, catalog, { signal }),
  })
  const adopt = useMutation({
    mutationFn: (form: FormData) => api(path, token, z.object({ id: z.guid() }), post({
      item_id: form.get("item"), program_id: form.get("program"),
      level_id: form.get("level") || null, existing_subject_id: form.get("existing") || null,
    })),
    onSuccess: () => cache.invalidateQueries({ queryKey: key }),
  })
  if (query.isPending) return <p role="status">{t("loading")}</p>
  if (query.isError) return <p role="alert">{t("common:requestError")}</p>
  const data = query.data
  const selected = data.items.find(row => row.id === item)
  const grades = scopeGrades(data.cycles, selected?.cycle_code, selected?.grade_position)
  const levels = data.levels.filter(row =>
    row.program_id === program && (!grades.length || grades.includes(row.position ?? 0)),
  )

  return <section className="grid gap-4 rounded-lg border p-4">
    {data.adopted.length > 0 && <ul className="grid gap-1">
      {data.adopted.map(row => <li key={row.id}>{row.label}</li>)}
    </ul>}
    {!data.programs.length ? <p>{t("catalogNeedsProgram")}</p> : <form onSubmit={event => {
      event.preventDefault()
      if (!adopt.isPending) adopt.mutate(new FormData(event.currentTarget))
    }}>
      <FieldGroup className="sm:max-w-xl">
        <Choice name="item" label={t("subject_id")} value={item} onChange={setItem}
          options={data.items.map(row => ({ id: row.id, label: `${row.code} · ${row.name}` }))} />
        <Choice name="program" label={t("program_id")} value={program} onChange={setProgram} options={choices(data.programs)} />
        <Choice key={`${program}:${item}`} name="level" label={t("level_id")} optional={!grades.length} options={choices(levels)} />
        <Choice key={item} name="existing" label={t("catalogExistingSubject")} optional options={choices(data.subjects)} />
        <PendingButton type="submit" className="self-start" pending={adopt.isPending}
          disabled={!item || !program || (!!grades.length && !levels.length)}>{t("catalogAdopt")}</PendingButton>
      </FieldGroup>
    </form>}
    {adopt.isError && <p role="alert">{t(adopt.error instanceof ApiError && adopt.error.status === 409
      ? "catalogAdoptConflict" : "common:requestError")}</p>}
    {adopt.isSuccess && <p role="status">{t("saved")}</p>}
  </section>
}
