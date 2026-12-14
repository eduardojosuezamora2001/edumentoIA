import { PendingButton } from "../../components/PendingButton"
import { toast } from "sonner"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { FormDialog, PageHeading, useActionConfirmation } from "../../components/WorkspaceUI"
import { useState } from "react"
import { Navigate, useParams } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { z } from "zod"
import { useAuth } from "../auth/provider"
import { api } from "../../services/http"
import { docSchema, input, panel, root, send } from "../../services/curriculum"
import { VersionPanel } from "./VersionPanel"
import { Assistant } from "./Assistant"
import { Plans } from "./Plans"
import { CurriculumCatalog } from "./CurriculumCatalog"
import { isRouteAccessDenied } from "../../routes/workspace-access"

export function CurriculumPage() {
  const { institutionId = "" } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("curriculum")
  const cache = useQueryClient()
  const token = session?.user.id ?? ""
  const valid = z.guid().safeParse(institutionId).success && !!token
  const [document, setDocument] = useState<string>()
  const [selected, setSelected] = useState<string[]>([])
  const [search, setSearch] = useState("")
  const [page, setPage] = useState(0)
  const [documentOpen, setDocumentOpen] = useState(false)
  const confirmation = useActionConfirmation()
  const [tab, setTab] = useState("library")
  const access = useQuery({
    queryKey: ["curriculum-access", institutionId, session?.user.id],
    enabled: valid,
    queryFn: () =>
      api(
        `${root(institutionId)}/capabilities`,
        token,
        z.object({
          review: z.boolean(),
          ai_available: z.boolean(),
          storage_available: z.boolean(),
        })
      ),
  })
  const documents = useQuery({
    queryKey: ["curriculum-documents", institutionId, search, page],
    enabled: access.isSuccess,
    queryFn: () =>
      api(
        `${root(institutionId)}/documents?${new URLSearchParams({ search, limit: "20", offset: String(page * 20) })}`,
        token,
        z.array(docSchema)
      ),
  })
  const official = useQuery({
    queryKey: ["official-curriculum", institutionId],
    enabled: !!access.data?.review,
    queryFn: () =>
      api(
        `${root(institutionId)}/official-sources`,
        token,
        z.array(
          z.object({
            document: docSchema,
            version_id: z.guid(),
            number: z.number(),
          })
        )
      ),
  })
  const create = useMutation({
    mutationFn: (data: unknown) =>
      send(`${root(institutionId)}/documents`, token, docSchema, data),
    onSuccess: async (item) => {
      setDocument(item.id)
      setDocumentOpen(false)
      toast.success(t("common:saved"))
      await cache.invalidateQueries({
        queryKey: ["curriculum-documents", institutionId],
      })
    },
  })
  const adopt = useMutation({
    mutationFn: (version: string) =>
      send(
        `${root(institutionId)}/versions/${version}/adopt`,
        token,
        z.object({ status: z.string() })
      ),
    onSuccess: () =>
      cache.invalidateQueries({
        queryKey: ["curriculum-documents", institutionId],
      }),
  })
  if (!valid) return <p role="alert">{t("invalidRoute")}</p>
  if (access.isPending) return <p role="status">{t("loading")}</p>
  if (isRouteAccessDenied(access.error, true)) return <Navigate to="/" replace />
  if (access.isError) return <p role="alert">{t("requestError")}</p>
  return (
    <>
      <PageHeading title={t("curriculum")} />
      <Tabs value={tab} onValueChange={setTab} className="min-w-0 gap-4">
        <div className="max-w-full overflow-x-auto pb-2">
          <TabsList variant="line" aria-label={t("sections")}>
            {["library", "assistant", "plans", ...(access.data?.review ? ["catalog"] : [])].map(item => (
              <TabsTrigger key={item} value={item}>{t(item)}</TabsTrigger>
            ))}
          </TabsList>
        </div>
        <TabsContent value={tab} className="grid min-w-0 gap-4">
      <p className="text-sm text-muted-foreground">
        {t("selectedSources", { count: selected.length })}
      </p>
      {tab === "catalog" && access.data?.review ? (
        <CurriculumCatalog institution={institutionId} token={token} />
      ) : tab === "assistant" ? (
        <Assistant
          institution={institutionId}
          token={token}
          selected={selected}
          aiReady={!!access.data?.ai_available}
        />
      ) : tab === "plans" ? (
        <Plans
          institution={institutionId}
          token={token}
          aiReady={!!access.data?.ai_available}
        />
      ) : (
        <>
          <section className={panel}>
            <h2 className="text-lg font-medium">{t("library")}</h2>
            <label>
              {t("search")}
              <input
                className={input}
                type="search"
                value={search}
                onChange={(event) => {
                  setSearch(event.target.value)
                  setPage(0)
                }}
              />
            </label>
            {documents.isPending ? (
              <p role="status">{t("loading")}</p>
            ) : documents.isError ? (
              <p role="alert">{t("requestError")}</p>
            ) : !documents.data.length ? (
              <p>{t("empty")}</p>
            ) : (
              <ul className="divide-y divide-border">
                {documents.data.map((item) => (
                  <li
                    key={item.id}
                    className="flex flex-wrap items-center justify-between gap-3 py-3"
                  >
                    <div>
                      <h3 className="font-medium">{item.title}</h3>
                      <p className="text-sm text-muted-foreground">
                        {t(item.scope)} · {item.provenance}
                      </p>
                    </div>
                    <Button
                      variant="outline"
                      onClick={() => setDocument(item.id)}
                    >
                      {t("versions")}
                    </Button>
                  </li>
                ))}
              </ul>
            )}
            <div className="flex justify-between">
              <Button
                variant="outline"
                disabled={!page}
                onClick={() => setPage(page - 1)}
              >
                {t("previous")}
              </Button>
              <Button
                variant="outline"
                disabled={documents.data?.length !== 20}
                onClick={() => setPage(page + 1)}
              >
                {t("next")}
              </Button>
            </div>
          </section>
          {document && (
            <VersionPanel
              key={document}
              institution={institutionId}
              document={document}
              token={token}
              storageReady={!!access.data?.storage_available}
              selected={selected}
              onSelect={setSelected}
            />
          )}
          <FormDialog open={documentOpen} onOpenChange={setDocumentOpen} title={t("newDocument")} trigger={t("newDocument")} pending={create.isPending}>
            <form
              className="flex flex-col gap-3"
              onSubmit={(event) => {
                event.preventDefault()
                const data = new FormData(event.currentTarget)
                const read = (key: string) => String(data.get(key) ?? "")
                const optional = (key: string) => read(key) || null
                create.mutate({
                  title: read("title"),
                  scope: read("scope"),
                  provenance: read("provenance"),
                  license: read("license"),
                  program_id: optional("program"),
                  level_id: optional("level"),
                  subject_id: optional("subject"),
                })
              }}
            >
              <label>
                {t("title")}
                <input
                  className={input}
                  name="title"
                  minLength={2}
                  maxLength={200}
                  required
                />
              </label>
              <label>
                {t("scope")}
                <select className={input} name="scope">
                  {["institutional", "personal", "official"].map((scope) => (
                    <option key={scope} value={scope}>
                      {t(scope)}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {t("provenance")}
                <textarea
                  className={input}
                  name="provenance"
                  minLength={3}
                  maxLength={2000}
                  required
                />
              </label>
              <label>
                {t("license")}
                <input
                  className={input}
                  name="license"
                  minLength={3}
                  maxLength={1000}
                  required
                />
              </label>
              {["program", "level", "subject"].map((field) => (
                <label key={field}>
                  {t(field)}
                  <input className={input} name={field} />
                </label>
              ))}
              <PendingButton pending={create.isPending} pendingAction="saving" type="submit">
                {t("create")}
              </PendingButton>
              {create.isError && <p role="alert">{t("requestError")}</p>}
            </form>
          </FormDialog>
          {access.data?.review && (
            <section className={panel}>
              <h2 className="text-lg font-medium">{t("officialCatalog")}</h2>
              {official.data?.map((item) => (
                <div
                  key={item.version_id}
                  className="flex flex-wrap items-center justify-between gap-3"
                >
                  <p>
                    {item.document.title} · v{item.number} ·{" "}
                    {item.document.license}
                  </p>
                  <PendingButton pending={adopt.isPending}
                    variant="success"

                    onClick={() => {
                      confirmation.ask(t("confirmAdopt"), () => adopt.mutate(item.version_id), "success")
                    }}
                  >
                    {t("adopt")}
                  </PendingButton>
                </div>
              ))}
              {adopt.isError && <p role="alert">{t("requestError")}</p>}
              {adopt.isSuccess && <p role="status">{t("adopted")}</p>}
            </section>
          )}
        </>
      )}
        </TabsContent>
      </Tabs>
      {confirmation.dialog}
    </>
  )
}
