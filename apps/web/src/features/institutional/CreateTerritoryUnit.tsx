import { PendingButton } from "../../components/PendingButton"
import { useId, useState, type FormEvent } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { z } from "zod"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { FormDialog } from "../../components/WorkspaceUI"
import { api, ApiError } from "../../services/http"
import { regionalDetailOptions, regionalDirectoryOptions, territoryUnit } from "./directory"

const input = z.object({
  code: z.string().trim().regex(/^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$/),
  name: z.string().trim().min(2).max(200),
  source_ref: z.string().trim().min(3).max(1000).optional(),
})

export function CreateTerritoryUnit({ userId, organizationId, regionId }: {
  userId: string
  organizationId: string
  regionId?: string
}) {
  const { t } = useTranslation()
  const id = useId()
  const cache = useQueryClient()
  const [open, setOpen] = useState(false)
  const [invalid, setInvalid] = useState(false)
  const title = t(regionId ? "territoryCreateCircuit" : "territoryCreateRegion")
  const root = `/organizations/${organizationId}/regional-directorates`
  const create = useMutation({
    mutationFn: (payload: z.infer<typeof input>) => api(regionId ? `${root}/${regionId}/circuits` : root, userId, territoryUnit, {
      method: "POST", body: JSON.stringify(payload),
    }),
    onSuccess: async () => {
      await cache.invalidateQueries({ queryKey: regionId
        ? regionalDetailOptions(userId, organizationId, regionId).queryKey
        : regionalDirectoryOptions(userId, organizationId).queryKey,
      })
      setOpen(false)
      toast.success(t("saved"))
    },
  })

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const parsed = input.safeParse({ code: form.get("code"), name: form.get("name"), source_ref: String(form.get("source_ref") ?? "").trim() || undefined })
    setInvalid(!parsed.success)
    if (parsed.success) create.mutate(parsed.data)
  }

  return <FormDialog open={open} onOpenChange={value => {
    if (value) { create.reset(); setInvalid(false) }
    setOpen(value)
  }} title={title} trigger={title} pending={create.isPending}>
    <form className="flex flex-col gap-4" onSubmit={submit}>
      <FieldGroup>
        <Field>
          <FieldLabel htmlFor={`${id}-code`}>{t("territoryCode")}</FieldLabel>
          <Input id={`${id}-code`} name="code" autoCapitalize="characters" maxLength={80} required />
        </Field>
        <Field>
          <FieldLabel htmlFor={`${id}-name`}>{t("name")}</FieldLabel>
          <Input id={`${id}-name`} name="name" minLength={2} maxLength={200} required />
        </Field>
        <Field>
          <FieldLabel htmlFor={`${id}-source`}>{t("territorySourceOptional")}</FieldLabel>
          <Input id={`${id}-source`} name="source_ref" maxLength={1000} />
        </Field>
      </FieldGroup>
      {invalid && <p role="alert" className="text-sm text-destructive">{t("territoryInvalidFields")}</p>}
      {create.isError && <p role="alert" className="text-sm text-destructive">{t(create.error instanceof ApiError && create.error.status === 409 ? "territoryDuplicateCode" : "requestError")}</p>}
      <PendingButton pending={create.isPending} pendingAction="saving" className="self-start" type="submit">{t("create")}</PendingButton>
    </form>
  </FormDialog>
}
