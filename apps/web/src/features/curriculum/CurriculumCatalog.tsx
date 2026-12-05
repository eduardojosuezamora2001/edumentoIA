import { PendingButton } from "../../components/PendingButton"
import { useActionConfirmation } from "../../components/WorkspaceUI"
import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { z } from "zod"
import { api } from "../../services/http"
import { docSchema, input, openSource, panel, root, send, versionSchema } from "../../services/curriculum"

const id = z.guid()
const catalogSchema = z.object({ id, title: z.string(), code: z.string(), kind: z.string() })
const editionSchema = z.object({ id, number: z.number(), published_at: z.string().nullable() })
const optionSchema = z.object({ id, name: z.string().optional(), code: z.string().optional() })
const scopeSchema = z.object({
  version_id: id, chunk_id: id, quote: z.string().min(5).max(1500),
  program_id: id, subject_id: id.nullable(), level_id: id.nullable(), cycle_id: id.nullable(),
  basis: z.enum(["explicit", "adaptation"]), layer: z.enum(["program", "cycle", "level"]),
})
type Scope = z.infer<typeof scopeSchema>
type Access = { institution: string; token: string }

function AcademicOption({ institution, token, resource, label, name, required = false }: Access & {
  resource: string; label: string; name: string; required?: boolean
}) {
  const { t } = useTranslation("curriculum")
  const choices = useQuery({
    queryKey: ["curriculum-academic-options", institution, resource, token],
    queryFn: () => api(`/institutions/${institution}/academic/${resource}?limit=100`, token, z.array(optionSchema)),
  })
  return (
    <label className="text-sm">{label}
      <select className={input} name={name} required={required}>
        <option value="">{t(required ? "selectOption" : "allCompatible")}</option>
        {choices.data?.map((row) => <option key={row.id} value={row.id}>{row.name ?? row.code ?? row.id}</option>)}
      </select>
      {choices.isError && <span role="alert">{t("requestError")}</span>}
    </label>
  )
}

function Classification({ institution, token, onClassified }: Access & { onClassified: (scope: Scope) => void }) {
  const { t } = useTranslation("curriculum")
  const [document, setDocument] = useState("")
  const [version, setVersion] = useState("")
  const [sourcePage, setSourcePage] = useState(1)
  const [layer, setLayer] = useState("")
  const [quote, setQuote] = useState("")
  const [invalid, setInvalid] = useState(false)
  const [sourceError, setSourceError] = useState(false)
  const url = root(institution)
  const documents = useQuery({
    queryKey: ["classification-documents", institution, token],
    queryFn: () => api(`${url}/documents?limit=100`, token, z.array(docSchema)),
  })
  const versions = useQuery({
    queryKey: ["classification-versions", institution, document, token],
    queryFn: () => api(`${url}/documents/${document}/versions`, token, z.array(versionSchema)),
    enabled: !!document,
  })
  const chunks = useQuery({
    queryKey: ["curriculum-chunks", version, sourcePage],
    queryFn: () => api(`${url}/versions/${version}/chunks?page=${sourcePage}`, token,
      z.array(z.object({ id, text: z.string() }))),
    enabled: !!version,
  })
  return (
    <form className="grid gap-3 sm:grid-cols-2" onSubmit={(event) => {
      event.preventDefault()
      const values = new FormData(event.currentTarget)
      const scope = scopeSchema.safeParse({
        ...Object.fromEntries(values), version_id: version, quote,
        subject_id: values.get("subject_id") || null,
        level_id: values.get("level_id") || null, cycle_id: values.get("cycle_id") || null,
      })
      setInvalid(!scope.success)
      if (scope.success) onClassified(scope.data)
    }}>
      <label className="text-sm">{t("classificationDocument")}
        <select className={input} value={document} required onChange={(event) => {
          setDocument(event.target.value); setVersion(""); setQuote(""); setSourcePage(1)
        }}>
          <option value="">{t("selectOption")}</option>
          {documents.data?.filter((item) => item.scope !== "personal").map((item) =>
            <option key={item.id} value={item.id}>{item.title}</option>)}
        </select>
      </label>
      <label className="text-sm">{t("classificationVersion")}
        <select className={input} value={version} required onChange={(event) => {
          setVersion(event.target.value); setQuote(""); setSourcePage(1)
        }}>
          <option value="">{t("selectOption")}</option>
          {versions.data?.filter((item) => item.status === "published").map((item) =>
            <option key={item.id} value={item.id}>v{item.number}</option>)}
        </select>
      </label>
      {version && <div className="flex flex-wrap items-end gap-3">
        <label className="text-sm">{t("sourcePage")}
          <Input type="number" min={1} max={versions.data?.find((item) => item.id === version)?.pages}
            value={sourcePage} onChange={(event) => { setSourcePage(Number(event.target.value) || 1); setQuote("") }} />
        </label>
        <Button type="button" variant="outline" onClick={() => {
          setSourceError(false)
          void openSource(institution, token, version, sourcePage).catch(() => setSourceError(true))
        }}>{t("openSource")}</Button>
      </div>}
      <label className="text-sm">{t("sourceExcerpt")}
        <select className={input} name="chunk_id" key={version + sourcePage} required onChange={(event) =>
          setQuote(chunks.data?.find((item) => item.id === event.target.value)?.text.slice(0, 1500) ?? "")}>
          <option value="">{t("selectOption")}</option>
          {chunks.data?.map((item) => <option key={item.id} value={item.id}>{item.text.slice(0, 110)}</option>)}
        </select>
      </label>
      <label className="text-sm sm:col-span-2">{t("quote")}
        <textarea className={input} value={quote} maxLength={1500} onChange={(event) => setQuote(event.target.value)} required />
      </label>
      <AcademicOption institution={institution} token={token} resource="programs" name="program_id" label={t("academicProgram")} required />
      <AcademicOption institution={institution} token={token} resource="subjects" name="subject_id" label={t("academicSubject")} />
      <label className="text-sm">{t("scopeLayer")}
        <select className={input} name="layer" required value={layer} onChange={(event) => setLayer(event.target.value)}>
          <option value="">{t("selectOption")}</option>
          {["program", "level", "cycle"].map((value) => <option key={value} value={value}>{t(`layer_${value}`)}</option>)}
        </select>
      </label>
      {layer === "level" && <AcademicOption institution={institution} token={token} resource="levels" name="level_id" label={t("layer_level")} required />}
      {layer === "cycle" && <AcademicOption institution={institution} token={token} resource="cycles" name="cycle_id" label={t("layer_cycle")} required />}
      <label className="text-sm">{t("scopeBasis")}
        <select className={input} name="basis" required>
          <option value="explicit">{t("basisExplicit")}</option>
          <option value="adaptation">{t("basisAdaptation")}</option>
        </select>
      </label>
      <Button type="submit" className="w-fit self-end" disabled={!quote}>{t("classifyExcerpt")}</Button>
      {(invalid || sourceError || documents.isError || versions.isError || chunks.isError) && <p role="alert">{t("requestError")}</p>}
    </form>
  )
}

export function CurriculumCatalog({ institution, token }: Access) {
  const { t } = useTranslation("curriculum")
  const confirmation = useActionConfirmation()
  const cache = useQueryClient()
  const base = root(institution)
  const [curriculumId, setCurriculumId] = useState("")
  const [scopes, setScopes] = useState<Scope[]>([])
  const [editionId, setEditionId] = useState("")
  const key = ["curriculum-catalog", institution, token]
  const catalog = useQuery({
    queryKey: key, queryFn: () => api(`${base}/catalog`, token, z.array(catalogSchema)),
  })
  const editionKey = ["curriculum-editions", institution, curriculumId, token]
  const editions = useQuery({
    queryKey: editionKey, enabled: !!curriculumId,
    queryFn: () => api(`${base}/catalog/${curriculumId}/editions`, token, z.array(editionSchema)),
  })
  const edition = editions.data?.find((item) => item.id === editionId)
  const create = useMutation({
    mutationFn: (body: FormData) => send(`${base}/catalog`, token, catalogSchema, Object.fromEntries(body)),
    onSuccess: async (item) => { setCurriculumId(item.id); setEditionId(""); setScopes([]); await cache.invalidateQueries({ queryKey: key }) },
  })
  const save = useMutation({
    mutationFn: () => send(`${base}/catalog/${curriculumId}/editions`, token, editionSchema, { scopes }),
    onSuccess: async (item) => { setEditionId(item.id); setScopes([]); await cache.invalidateQueries({ queryKey: editionKey }) },
  })
  const publish = useMutation({
    mutationFn: () => send(`${base}/editions/${editionId}/publish`, token, editionSchema),
    onSuccess: () => cache.invalidateQueries({ queryKey: editionKey }),
  })
  const assign = useMutation({
    mutationFn: (data: FormData) => send(`${base}/assignments`, token, z.object({ id }), {
      ...Object.fromEntries(data), edition_id: editionId,
      ends_on: data.get("ends_on") || null,
      subject_id: data.get("subject_id") || null, level_id: data.get("level_id") || null,
      group_id: data.get("group_id") || null, offering_id: data.get("offering_id") || null,
    }),
    onSuccess: () => cache.invalidateQueries({ queryKey: ["curriculum-references", institution] }),
  })
  return (
    <section className={panel}>
      <h2 className="text-lg font-medium">{t("catalog")}</h2>
      <form className="grid items-end gap-3 sm:grid-cols-2" onSubmit={(event) => {
        event.preventDefault(); create.mutate(new FormData(event.currentTarget))
      }}>
        <label className="text-sm">{t("catalogCode")}<Input name="code" required maxLength={40} /></label>
        <label className="text-sm">{t("title")}<Input name="title" required minLength={2} maxLength={200} /></label>
        <label className="text-sm">{t("scope")}
          <select className={input} name="kind">
            <option value="curriculum">{t("curriculum")}</option>
            <option value="institutional_plan">{t("institutional_plan")}</option>
          </select>
        </label>
        <PendingButton pending={create.isPending} pendingAction="saving" type="submit" className="w-fit">{t("create")}</PendingButton>
      </form>
      <label className="text-sm">{t("catalog")}
        <select className={input} value={curriculumId} onChange={(event) => {
          setCurriculumId(event.target.value); setEditionId(""); setScopes([])
        }}>
          <option value="">{t("selectOption")}</option>
          {catalog.data?.map((item) => <option key={item.id} value={item.id}>{item.code} · {item.title}</option>)}
        </select>
      </label>
      {curriculumId && (
        <>
          <details className="rounded-md border border-border p-4">
            <summary className="cursor-pointer font-medium">{t("newEdition")}</summary>
            <div className="mt-3 flex flex-col gap-3">
              <Classification institution={institution} token={token}
                onClassified={(scope) => setScopes((prior) => [...prior, scope].slice(0, 500))} />
              {scopes.map((scope, index) => <div key={index} className="flex flex-wrap items-center gap-2">
                <span className="text-sm">{t(`layer_${scope.layer}`)} · {scope.quote.slice(0, 130)}</span>
                <Button type="button" variant="outline" size="sm" onClick={() => setScopes((prior) => prior.filter((_, row) => row !== index))}>{t("remove")}</Button>
              </div>)}
              <PendingButton pending={save.isPending} pendingAction="saving" className="w-fit" disabled={!scopes.length || save.isPending} onClick={() => save.mutate()}>{t("saveEdition")}</PendingButton>
            </div>
          </details>
          <label className="text-sm">{t("classificationVersion")}
            <select className={input} value={editionId} onChange={(event) => setEditionId(event.target.value)}>
              <option value="">{t("selectOption")}</option>
              {editions.data?.map((item) => <option key={item.id} value={item.id}>
                v{item.number} · {t(item.published_at ? "published" : "draft")}
              </option>)}
            </select>
          </label>
          {edition && !edition.published_at && <PendingButton pending={publish.isPending} pendingAction="publishing" className="w-fit"
            onClick={() => { confirmation.ask(t("confirmPublish"), () => publish.mutate()) }}>{t("publish")}</PendingButton>}
          {edition?.published_at && <form className="grid gap-3 sm:grid-cols-2" onSubmit={(event) => {
            event.preventDefault(); assign.mutate(new FormData(event.currentTarget))
          }}>
            <AcademicOption institution={institution} token={token} resource="programs" name="program_id" label={t("academicProgram")} required />
            <AcademicOption institution={institution} token={token} resource="subjects" name="subject_id" label={t("academicSubject")} />
            <AcademicOption institution={institution} token={token} resource="levels" name="level_id" label={t("layer_level")} />
            <AcademicOption institution={institution} token={token} resource="offerings" name="offering_id" label={t("academicOffering")} />
            <AcademicOption institution={institution} token={token} resource="groups" name="group_id" label={t("groupSelect")} />
            <label className="text-sm">{t("assignmentStart")}<Input type="date" name="starts_on" required /></label>
            <label className="text-sm">{t("assignmentEnd")}<Input type="date" name="ends_on" /></label>
            <PendingButton pending={assign.isPending} type="submit" className="w-fit">{t("assignEdition")}</PendingButton>
          </form>}
        </>
      )}
      {(catalog.isPending || editions.isFetching) && <p role="status">{t("loading")}</p>}
      {(catalog.isError || editions.isError || create.isError || save.isError || publish.isError || assign.isError) && <p role="alert">{t("requestError")}</p>}
      {assign.isSuccess && <p role="status">{t("saved")}</p>}
      {confirmation.dialog}
    </section>
  )
}
