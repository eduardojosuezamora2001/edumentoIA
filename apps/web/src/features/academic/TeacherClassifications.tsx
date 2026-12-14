import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { api } from "../../services/http"

const classification = z.object({ category: z.string().trim().min(1).max(120), specialty: z.string().trim().min(1).max(120) })
const response = z.object({ items: z.array(classification) })

export function TeacherClassifications({ path, token }: { path: string; token: string }) {
  const { t } = useTranslation("common")
  const client = useQueryClient()
  const queryKey = ["teacher-classifications", path, token]
  const query = useQuery({
    queryKey,
    queryFn: ({ signal }) => api(path, token, response, { signal }),
  })
  const mutation = useMutation({
    mutationFn: (items: z.infer<typeof response>["items"]) => api(path, token, response, {
      method: "PUT", body: JSON.stringify({ items }),
    }),
    onSuccess: data => client.setQueryData(queryKey, data),
  })
  if (query.isPending) return <p role="status">{t("loading")}</p>
  if (query.isError) return <p role="alert">{t("requestError")}</p>
  const items = query.data.items

  return <div className="grid gap-4">
    {items.length ? <ul className="divide-y rounded-lg border">{items.map((item, index) =>
      <li key={JSON.stringify(item)} className="flex flex-wrap items-center justify-between gap-2 p-3">
        <span>{item.category} · {item.specialty}</span>
        <Button type="button" variant="outline" disabled={mutation.isPending}
          onClick={() => mutation.mutate(items.filter((_, position) => position !== index))}>
          {t("teacherClassifications.remove")}
        </Button>
      </li>
    )}</ul> : <p>{t("teacherClassifications.empty")}</p>}
    <form className="flex flex-wrap items-end gap-3" onSubmit={event => {
      event.preventDefault()
      const form = event.currentTarget
      const fields = new FormData(form)
      const item = classification.safeParse({ category: fields.get("category"), specialty: fields.get("specialty") })
      if (item.success && !mutation.isPending && items.length < 30) {
        mutation.mutate([...items, item.data], { onSuccess: () => form.reset() })
      }
    }}>
      <label className="grid gap-1">{t("teacherClassifications.category")}
        <Input name="category" required maxLength={120} placeholder={t("teacherClassifications.categoryExample")} />
      </label>
      <label className="grid gap-1">{t("teacherClassifications.specialty")}
        <Input name="specialty" required maxLength={120} placeholder={t("teacherClassifications.specialtyExample")} />
      </label>
      <Button type="submit" disabled={mutation.isPending || items.length >= 30}>{t("teacherClassifications.add")}</Button>
    </form>
    {mutation.isError && <p role="alert">{t("teacherClassifications.saveError")}</p>}
    {mutation.isSuccess && <p role="status">{t("teacherClassifications.saved")}</p>}
  </div>
}
