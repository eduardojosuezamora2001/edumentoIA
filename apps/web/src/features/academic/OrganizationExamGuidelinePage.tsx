import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState, type FormEvent } from "react"
import { useTranslation } from "react-i18next"
import { Link, useParams } from "react-router-dom"
import { toast } from "sonner"
import { z } from "zod"
import { PendingButton } from "../../components/PendingButton"
import { Button } from "@workspace/ui/components/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { useAuth } from "../auth/provider"
import { ApiError, api } from "../../services/http"

const defaultSource = "https://cajadeherramientas.mep.go.cr/faro_referencias/4_ref_apoyos_eval/componentes/pruebas/lineamientos_prueba_escrita.pdf"
const defaultTitle = "Lineamientos técnicos para la elaboración de la prueba escrita en el marco de transformación curricular"
const guidelineSchema = z.object({
  id: z.guid(),
  number: z.number().int().positive(),
  title: z.string(),
  source_url: z.url(),
  published_at: z.string(),
  size: z.number().int().positive(),
})
const signedUrlSchema = z.object({ url: z.url(), expires_in: z.number().positive() })

export function OrganizationExamGuidelinePage() {
  const { organizationId = "" } = useParams()
  const { session } = useAuth()
  const token = session?.user.id ?? ""
  const { t } = useTranslation("academic")
  const queryClient = useQueryClient()
  const [title, setTitle] = useState(defaultTitle)
  const [sourceUrl, setSourceUrl] = useState(defaultSource)
  const [file, setFile] = useState<File | null>(null)
  const [confirmed, setConfirmed] = useState(false)
  const path = `/organizations/${organizationId}/academic-guidelines/exam`
  const guideline = useQuery({
    queryKey: ["organization-exam-guideline", organizationId, token],
    enabled: !!token && z.guid().safeParse(organizationId).success,
    retry: false,
    queryFn: ({ signal }) => api(path, token, guidelineSchema.nullable(), { signal }),
  })
  const publish = useMutation({
    mutationFn: async () => {
      if (!file) throw new Error("missing_file")
      const query = new URLSearchParams({ title: title.trim(), source_url: sourceUrl.trim() })
      return api(`${path}?${query}`, token, guidelineSchema, {
        method: "POST",
        headers: { "Content-Type": "application/pdf" },
        body: file,
      })
    },
    onSuccess: async result => {
      setFile(null)
      setConfirmed(false)
      await queryClient.invalidateQueries({ queryKey: ["organization-exam-guideline", organizationId] })
      toast.success(t("examGuidelinePublished", { number: result.number }))
    },
  })
  const download = useMutation({
    mutationFn: () => api(`${path}/source`, token, signedUrlSchema),
    onSuccess: result => window.open(result.url, "_blank", "noopener,noreferrer"),
  })
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!guideline.isSuccess || !file || !confirmed || publish.isPending) return
    publish.mutate()
  }
  const readStatus = guideline.error instanceof ApiError ? guideline.error.status : null
  const publishStatus = publish.error instanceof ApiError ? publish.error.status : null

  return <main className="mx-auto grid w-full max-w-5xl gap-6 p-4 sm:p-6">
    <div className="grid gap-2">
      <Link className="w-fit text-sm text-muted-foreground underline underline-offset-4" to={`/organizations/${organizationId}`}>
        {t("catalogBackOrganization")}
      </Link>
      <h1 className="text-3xl font-bold tracking-tight">{t("examGuidelineTitle")}</h1>
      <p className="max-w-3xl text-muted-foreground">{t("examGuidelineDescription")}</p>
    </div>

    {guideline.isPending && <p role="status">{t("loading")}</p>}
    {guideline.isError && <div className="flex flex-wrap items-center gap-3 rounded-lg border p-4">
      <p role="alert" className="text-sm text-destructive">{t(readStatus === 403 ? "examGuidelineForbidden" : "examGuidelineReadError")}</p>
      {readStatus !== 403 && <Button type="button" variant="outline" onClick={() => void guideline.refetch()} disabled={guideline.isFetching}>
        {t("examGuidelineRetry")}
      </Button>}
    </div>}
    {guideline.isSuccess && !guideline.data && <p className="text-sm text-muted-foreground">{t("examGuidelineEmpty")}</p>}

    {guideline.data ? <Card className="border-primary/25">
      <CardHeader>
        <CardTitle>{t("examGuidelineCurrent")}</CardTitle>
        <CardDescription>{guideline.data.title} · v{guideline.data.number}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-2 text-sm">
        <p>{new Intl.DateTimeFormat(undefined, { dateStyle: "long" }).format(new Date(guideline.data.published_at))}</p>
        <a className="break-all text-primary underline underline-offset-4" href={guideline.data.source_url} target="_blank" rel="noreferrer">
          {t("examGuidelineOfficialReference")}
        </a>
      </CardContent>
      <CardFooter>
        <PendingButton variant="outline" pending={download.isPending} onClick={() => download.mutate()}>
          {t("examGuidelineDownload")}
        </PendingButton>
      </CardFooter>
      {download.isError && <CardContent><p role="alert" className="text-sm text-destructive">{t("examGuidelineDownloadError")}</p></CardContent>}
    </Card> : null}

    <Card>
      <CardHeader>
        <CardTitle>{guideline.data ? t("examGuidelineReplace") : t("examGuidelinePublish")}</CardTitle>
        <CardDescription>{t("examGuidelineOfficialHelp")}</CardDescription>
      </CardHeader>
      <CardContent>
        <form id="exam-guideline-form" onSubmit={submit}>
          <FieldGroup className="grid gap-5">
          <Field>
            <FieldLabel htmlFor="exam-guideline-title">{t("examGuidelineTitleField")}</FieldLabel>
            <Input id="exam-guideline-title" value={title} onChange={event => setTitle(event.target.value)} minLength={3} maxLength={200} required />
          </Field>
          <Field>
            <FieldLabel htmlFor="exam-guideline-source">{t("examGuidelineSourceField")}</FieldLabel>
            <Input id="exam-guideline-source" type="url" value={sourceUrl} onChange={event => setSourceUrl(event.target.value)} required />
            <a className="w-fit text-sm text-primary underline underline-offset-4" href={defaultSource} target="_blank" rel="noreferrer">{t("examGuidelineOpenOfficial")}</a>
          </Field>
          <Field>
            <FieldLabel htmlFor="exam-guideline-pdf">{t("examGuidelineFile")}</FieldLabel>
            <Input id="exam-guideline-pdf" type="file" accept="application/pdf,.pdf" onChange={event => setFile(event.target.files?.[0] ?? null)} required />
            <p className="text-sm text-muted-foreground">{t("examGuidelineFileHelp")}</p>
          </Field>
          <Field orientation="horizontal">
            <input id="exam-guideline-confirm" className="size-4 accent-primary" type="checkbox" checked={confirmed} onChange={event => setConfirmed(event.target.checked)} required />
            <FieldLabel htmlFor="exam-guideline-confirm" className="font-normal">{t("examGuidelineConfirm")}</FieldLabel>
          </Field>
          </FieldGroup>
        </form>
        {publish.isError && <p role="alert" className="mt-4 text-sm text-destructive">
          {t(publishStatus === 403 ? "examGuidelineForbidden"
            : publishStatus === 413 ? "examGuidelineTooLarge"
              : publishStatus === 415 ? "examGuidelineInvalidPdf"
                : publishStatus === 422 ? "examGuidelineInvalidFields" : "examGuidelineError")}
        </p>}
      </CardContent>
      <CardFooter className="justify-end border-t pt-5">
        <PendingButton form="exam-guideline-form" type="submit" pending={publish.isPending} pendingAction="publishing" disabled={!guideline.isSuccess || !file || !confirmed || !title.trim()}>
          {guideline.data ? t("examGuidelineReplace") : t("examGuidelinePublish")}
        </PendingButton>
      </CardFooter>
    </Card>
  </main>
}
