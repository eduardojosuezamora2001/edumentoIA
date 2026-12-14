import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { api } from "../../services/http"

const response = z.object({ items: z.array(z.string()) })
const areaSchema = z.string().trim().min(1).max(120)
const commonAreas = {
  social_studies: "Estudios Sociales",
  mathematics: "Matemáticas",
  computer_science: "Informática",
} as const

export function TeacherAreas({ path, token }: { path: string; token: string }) {
  const { t } = useTranslation("common")
  const client = useQueryClient()
  const queryKey = ["teacher-areas", path, token]
  const query = useQuery({ queryKey, queryFn: ({ signal }) => api(path, token, response, { signal }) })
  const mutation = useMutation({
    mutationFn: (items: string[]) => api(path, token, response, { method: "PUT", body: JSON.stringify({ items }) }),
    onSuccess: data => client.setQueryData(queryKey, data),
  })

  if (query.isPending) return <p role="status">{t("loading")}</p>
  if (query.isError) return <p role="alert">{t("requestError")}</p>
  const items = query.data.items
  const addArea = (value: string, reset?: () => void) => {
    const parsed = areaSchema.safeParse(value)
    if (!parsed.success || mutation.isPending || items.length >= 30) return
    if (items.some(item => item.localeCompare(parsed.data, undefined, { sensitivity: "accent" }) === 0)) return
    mutation.mutate([...items, parsed.data], { onSuccess: reset })
  }

  return <div className="grid gap-4">
    <p className="text-sm text-muted-foreground">{t("teacherAreas.help")}</p>
    {items.length ? <ul className="flex flex-wrap gap-2" aria-label={t("teacherAreas.title")}>
      {items.map(area => <li key={area} className="flex items-center gap-2 rounded-full border px-3 py-1">
        <span>{area}</span>
        <Button type="button" size="sm" variant="ghost" disabled={mutation.isPending}
          aria-label={t("teacherAreas.removeArea", { area })}
          onClick={() => mutation.mutate(items.filter(item => item !== area))}>{t("teacherClassifications.remove")}</Button>
      </li>)}
    </ul> : <p>{t("teacherAreas.empty")}</p>}
    <div className="flex flex-wrap gap-2">
      {Object.entries(commonAreas).map(([key, area]) => <Button key={key} type="button" variant="outline" size="sm"
        disabled={mutation.isPending || items.some(item => item.toLocaleLowerCase() === area.toLocaleLowerCase())}
        onClick={() => addArea(area)}>{t(`teacherAreas.common.${key}`)}</Button>)}
    </div>
    <form className="flex flex-wrap items-end gap-3" onSubmit={event => {
      event.preventDefault()
      const form = event.currentTarget
      addArea(new FormData(form).get("area")?.toString() ?? "", () => form.reset())
    }}>
      <label className="grid gap-1">{t("teacherAreas.addLabel")}
        <Input name="area" required maxLength={120} placeholder={t("teacherAreas.example")} />
      </label>
      <Button type="submit" disabled={mutation.isPending || items.length >= 30}>{t("teacherClassifications.add")}</Button>
    </form>
    {mutation.isError && <p role="alert">{t("teacherAreas.saveError")}</p>}
    {mutation.isSuccess && <p role="status">{t("teacherAreas.saved")}</p>}
  </div>
}
