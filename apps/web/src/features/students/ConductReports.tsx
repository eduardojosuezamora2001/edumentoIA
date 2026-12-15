import { PendingButton } from "../../components/PendingButton"
import { useId, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { FormDialog } from "../../components/WorkspaceUI"
import { api } from "../../services/http"

const points = { very_minor: 5, minor: 10, serious: 20, very_serious: 35, critical: 50 } as const
const categories = z.enum(Object.keys(points) as [keyof typeof points, ...(keyof typeof points)[]])
const report = z.object({ id: z.guid(), category: categories, occurred_at: z.string(), description: z.string(), reference_points: z.number(), proposed_action: z.string().nullable() })
type Scope = { base: string; recordId: string; userId: string; groupId?: string }
const queryKey = ({ base, recordId, userId }: Scope) => ["conduct-reports", base, recordId, userId]
const endpoint = ({ base, recordId }: Scope) => `${base}/students/${recordId}/conduct-reports`

export function ConductReportDialog({ scope, name, close }: { scope: Scope; name: string; close: () => void }) {
  const { t } = useTranslation("students")
  const id = useId()
  const cache = useQueryClient()
  const [category, setCategory] = useState<z.infer<typeof categories>>("very_minor")
  const create = useMutation({
    mutationFn: (body: object) => api(
      endpoint(scope) + (scope.groupId ? `?${new URLSearchParams({ group_id: scope.groupId })}` : ""),
      scope.userId, report, { method: "POST", body: JSON.stringify(body) },
    ),
    onSuccess: () => { void cache.invalidateQueries({ queryKey: queryKey(scope) }); toast.success(t("conduct.saved")); close() },
  })
  return <FormDialog open onOpenChange={open => { if (!open) close() }} title={t("conduct.create")} description={name} pending={create.isPending}>
    <form className="flex flex-col gap-4" onSubmit={event => {
      event.preventDefault()
      const data = new FormData(event.currentTarget)
      const date = new Date(String(data.get("occurred_at")))
      if (!Number.isFinite(date.valueOf())) return
      create.mutate({ category, occurred_at: date.toISOString(), description: String(data.get("description")).trim(), proposed_action: String(data.get("action")).trim() || null })
    }}>
      <FieldGroup>
        <Field><FieldLabel htmlFor={`${id}-date`}>{t("conduct.date")}</FieldLabel><Input id={`${id}-date`} type="datetime-local" name="occurred_at" required /></Field>
        <Field><FieldLabel htmlFor={`${id}-category`}>{t("conduct.category")}</FieldLabel>
          <NativeSelect className="w-full" id={`${id}-category`} value={category} onChange={event => setCategory(categories.parse(event.target.value))}>
            {categories.options.map(key => <NativeSelectOption key={key} value={key}>{t(`conduct.options.${key}.name`)}</NativeSelectOption>)}
          </NativeSelect>
        </Field>
      </FieldGroup>
      <dl className="grid gap-2 rounded-md border p-3 text-sm" aria-live="polite">
        <div><dt className="font-medium">{t("conduct.referencePoints")}</dt><dd>{t("conduct.points", { count: points[category] })}</dd></div>
        <div><dt className="font-medium">{t("conduct.examples")}</dt><dd>{t(`conduct.options.${category}.examples`)}</dd></div>
        <div><dt className="font-medium">{t("conduct.correction")}</dt><dd>{t(`conduct.options.${category}.action`)}</dd></div>
      </dl>
      <p className="text-sm text-muted-foreground">{t("conduct.notice")}</p>
      <FieldGroup>
        <Field><FieldLabel htmlFor={`${id}-description`}>{t("conduct.description")}</FieldLabel><textarea className="min-h-24 w-full rounded-md border border-input bg-background p-2 text-sm" id={`${id}-description`} name="description" minLength={10} maxLength={4000} required /></Field>
        <Field><FieldLabel htmlFor={`${id}-action`}>{t("conduct.proposal")}</FieldLabel><Input id={`${id}-action`} name="action" maxLength={1500} /></Field>
      </FieldGroup>
      {create.isError && <p role="alert" className="text-sm text-destructive">{t("conduct.error")}</p>}
      <PendingButton pending={create.isPending} pendingAction="saving" type="submit" className="self-start">{t("conduct.save")}</PendingButton>
    </form>
  </FormDialog>
}

export function ConductHistory({ scope }: { scope: Scope }) {
  const { t, i18n } = useTranslation("students")
  const [page, setPage] = useState(0)
  const query = useQuery({ queryKey: [...queryKey(scope), page], queryFn: ({ signal }) => api(`${endpoint(scope)}?limit=20&offset=${page * 20}`, scope.userId, z.array(report), { signal }) })
  return <section className="flex flex-col gap-3 rounded-lg border bg-card p-4">
    <h2 className="text-lg font-medium">{t("conduct.history")}</h2>
    {query.isPending ? <p role="status">{t("loading")}</p> : query.isError ? <p role="alert">{t("requestError")}</p> : query.data.length ? <ul className="divide-y">
      {query.data.map(item => <li className="flex flex-col gap-1 py-3 text-sm" key={item.id}>
        <h3 className="font-medium">{t(`conduct.options.${item.category}.name`)} · {t("conduct.points", { count: item.reference_points })}</h3>
        <time dateTime={item.occurred_at}>{new Date(item.occurred_at).toLocaleString(i18n.language)}</time>
        <p className="whitespace-pre-wrap break-words">{item.description}</p>
        {item.proposed_action && <p className="break-words">{t("conduct.proposal")}: {item.proposed_action}</p>}
      </li>)}
    </ul> : <p>{t("conduct.empty")}</p>}
    {(page > 0 || (query.data?.length ?? 0) === 20) && <div className="flex gap-2">
      <Button variant="outline" disabled={page === 0} onClick={() => setPage(page - 1)}>{t("previousPage")}</Button>
      <Button variant="outline" disabled={(query.data?.length ?? 0) < 20} onClick={() => setPage(page + 1)}>{t("nextPage")}</Button>
    </div>}
  </section>
}
