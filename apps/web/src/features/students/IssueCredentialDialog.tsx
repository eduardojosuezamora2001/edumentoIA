import type { FormEvent } from "react"
import { useMutation } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@workspace/ui/components/dialog"
import { Input } from "@workspace/ui/components/input"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { PendingButton } from "../../components/PendingButton"
import { api } from "../../services/http"

export function IssueCredentialDialog({ base, record, name, user, close }: {
  base: string; record: string; name: string; user: string; close: () => void
}) {
  const { t } = useTranslation("common")
  const issue = useMutation({
    mutationFn: ({ file, params }: { file: File; params: URLSearchParams }) =>
      api(`${base}/students/${record}/credentials?${params}`, user, z.object({ id: z.guid() }),
        { method: "POST", body: file, headers: { "Content-Type": "application/pdf" } }),
  })
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const file = data.get("file")
    if (!(file instanceof File) || !file.size) return
    const params = new URLSearchParams()
    for (const key of ["title", "kind", "issued_on"]) params.set(key, String(data.get(key) ?? ""))
    issue.mutate({ file, params })
  }
  return <Dialog open onOpenChange={open => { if (!open && !issue.isPending) close() }}>
    <DialogContent>
      <DialogHeader>
        <DialogTitle>{t("accountProfile.issue")}</DialogTitle>
        <DialogDescription>{name}</DialogDescription>
      </DialogHeader>
      {issue.isSuccess ? <p role="status">{t("accountProfile.issued")}</p> :
        <form className="grid gap-3" onSubmit={submit}>
          <label className="grid gap-1">{t("accountProfile.documentTitle")}<Input name="title" minLength={2} maxLength={200} required /></label>
          <label className="grid gap-1">{t("accountProfile.documentKind")}
            <NativeSelect name="kind">
              <NativeSelectOption value="certificate">{t("accountProfile.certificate")}</NativeSelectOption>
              <NativeSelectOption value="diploma">{t("accountProfile.diploma")}</NativeSelectOption>
            </NativeSelect>
          </label>
          <label className="grid gap-1">{t("accountProfile.issuedOn")}<Input name="issued_on" type="date" required /></label>
          <label className="grid gap-1">{t("accountProfile.pdf")}<Input name="file" type="file" accept="application/pdf" required /></label>
          {issue.isError && <p role="alert">{t("accountProfile.error")}</p>}
          <PendingButton pending={issue.isPending} type="submit">{t("accountProfile.issue")}</PendingButton>
        </form>}
    </DialogContent>
  </Dialog>
}
