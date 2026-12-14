import { PendingButton } from "../../components/PendingButton"
import { toast } from "sonner"
import { FolioBand } from "../../components/FolioBand"
import { ArrowRight01Icon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"
import { FieldGroup } from "@workspace/ui/components/field"
import { Empty, EmptyHeader, EmptyTitle } from "@workspace/ui/components/empty"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { FilterHeading, FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { FormDialog, useActionConfirmation } from "../../components/WorkspaceUI"
import { useState, type ComponentProps } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link, Navigate, useParams } from "react-router-dom"
import { isRouteAccessDenied } from "../../routes/workspace-access"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { useAuth } from "../auth/provider"
import { api, ApiError } from "../../services/http"
import { CatalogDocumentScope, Choice } from "./CatalogScopeFields"
import { catalogCycles, catalogItem, catalogRegulation, planningIndexPending, post, scopeGrades } from "./catalog-contract"
import { PlanningAnalysis } from "./PlanningAnalysis"

function catalogCreateError(error: unknown) {
  return error instanceof ApiError && error.status === 409 && error.detail === "Catalog code already exists"
    ? "catalogDuplicateCode"
    : "requestError"
}

export function OrganizationCatalog() {
  const { organizationId = "" } = useParams()
  const { session } = useAuth()
  const token = session?.user.id ?? ""
  return <OrganizationCatalogScreen key={`${organizationId}:${token}`} organizationId={organizationId} token={token} />
}

function OrganizationCatalogScreen({ organizationId, token }: { organizationId: string; token: string }) {
  const { t } = useTranslation("academic")
  const [category, setCategory] = useState("all")
  const [search, setSearch] = useState("")
  const [limit, setLimit] = useState(20)
  const [requestedPage, setPage] = useState(1)
  const enabled = !!token && z.guid().safeParse(organizationId).success
  const path = `/organizations/${organizationId}/academic-catalog`
  const key = ["organization-catalog", organizationId, token]
  const items = useQuery({
    queryKey: key,
    enabled,
    retry: false,
    queryFn: () => api(path, token, z.array(catalogItem)),
  })
  const cycles = useQuery({
    queryKey: [...key, "cycles"],
    enabled,
    queryFn: () => api(`${path}/cycles`, token, catalogCycles),
  })
  const cyclesList = cycles.data ?? []
  const capability = useQuery({
    queryKey: [...key, "publication-capability"],
    enabled,
    queryFn: () => api(`${path}/publication-capability`, token, z.boolean()),
  })
  function resetFilters() {
    setCategory("all")
    setSearch("")
    setPage(1)
  }
  function changeCategory(value: string) {
    setCategory(value)
    setPage(1)
  }
  function changeSearch(value: string) {
    setSearch(value)
    setPage(1)
  }
  const needle = search.trim().toLocaleLowerCase()
  const matches = (items.data ?? []).filter(item =>
    (category === "all" || item.kind === category) &&
    (!needle || [item.code, item.name].some(value => value.toLocaleLowerCase().includes(needle)))
  )
  const page = Math.min(requestedPage, Math.max(1, Math.ceil(matches.length / limit)))
  const rows = matches.slice((page - 1) * limit, page * limit)
  const loading = enabled && (items.isPending || cycles.isPending)
  const ready = items.isSuccess && cycles.isSuccess
  if (isRouteAccessDenied(items.error, true)) return <Navigate to="/" replace />
  return (
    <section className="grid min-w-0 gap-5">
      <Link className="w-fit text-sm underline underline-offset-4" to={`/organizations/${organizationId}`}>
        {t("catalogBackOrganization")}
      </Link>
      <FilterLayout presentation="cards">
        <FilterHeading title={t("organizationCatalog")} description={t("catalogSourceHelp")}>
          <CreateCatalogItem ready={ready} path={path} token={token} cycles={cyclesList}
            canPublish={capability.data === true} catalogKey={key} onCreated={resetFilters} />
        </FilterHeading>
        {ready && <CatalogFilters category={category} search={search}
          onCategoryChange={changeCategory} onSearchChange={changeSearch} />}
        <FilterPanel>
          <FilterResults filterKey={JSON.stringify([category, needle])} limit={limit} page={page} loading={loading}>
            <CatalogResults unavailable={!enabled || items.isError || cycles.isError}
              loading={loading} hasItems={Boolean(items.data?.length)} rows={rows}
              path={path} token={token} canPublish={capability.data === true} cycles={cyclesList} catalogKey={key} />
          </FilterResults>
          <FilterPagination
            limit={limit}
            page={page}
            loading={loading}
            onLimitChange={value => { setLimit(value); setPage(1) }}
            hasPrevious={page > 1}
            hasNext={page * limit < matches.length}
            previous={() => setPage(page - 1)}
            next={() => setPage(page + 1)}
          />
        </FilterPanel>
      </FilterLayout>
    </section>
  )
}

const catalogCategories = ["all", "subject", "course", "specialty"] as const

function CatalogFilters({ category, search, onCategoryChange, onSearchChange }: {
  category: string
  search: string
  onCategoryChange: (value: string) => void
  onSearchChange: (value: string) => void
}) {
  const { t } = useTranslation("academic")
  const searchLabel = t("common:workspaceSearch")
  return (
    <div className="flex min-w-0 flex-wrap items-center justify-between gap-3 rounded-lg border bg-card p-4">
      <div role="group" aria-label={t("kind")} className="flex flex-wrap gap-2">
        {catalogCategories.map(group => (
          <Button key={group} type="button" size="sm"
            variant={category === group ? "secondary" : "outline"} aria-pressed={category === group}
            onClick={() => onCategoryChange(group)}>
            {group === "all" ? t("common:workspaceAll") : t(`catalogKind_${group}`)}
          </Button>
        ))}
      </div>
      <Input type="search" className="min-h-10 w-full sm:max-w-xs" value={search}
        onChange={event => onSearchChange(event.target.value)} aria-label={searchLabel} placeholder={searchLabel} />
    </div>
  )
}

function CatalogResults({ unavailable, loading, hasItems, rows, ...itemProps }: {
  unavailable: boolean
  loading: boolean
  hasItems: boolean
  rows: z.infer<typeof catalogItem>[]
} & Omit<ComponentProps<typeof CatalogItem>, "item">) {
  const { t } = useTranslation("academic")
  if (unavailable) return <p className="p-4" role="alert">{t("requestError")}</p>
  if (loading) return <p className="p-4" role="status">{t("loading")}</p>
  if (!rows.length) return (
    <Empty className="border bg-card">
      <EmptyHeader><EmptyTitle>{hasItems ? t("common:workspaceNoMatches") : t("catalogEmpty")}</EmptyTitle></EmptyHeader>
    </Empty>
  )
  return (
    <ul className="grid items-start gap-4 p-1 sm:grid-cols-2 xl:grid-cols-3">
      {rows.map(item => (
        <li key={item.id} className="min-w-0"><CatalogItem {...itemProps} item={item} /></li>
      ))}
    </ul>
  )
}

function CreateCatalogItem({ ready, path, token, cycles: cyclesList, canPublish, catalogKey, onCreated }: {
  ready: boolean
  path: string
  token: string
  cycles: z.infer<typeof catalogCycles>
  canPublish: boolean
  catalogKey: string[]
  onCreated: () => void
}) {
  const { t } = useTranslation("academic")
  const cache = useQueryClient()
  const [createOpen, setCreateOpen] = useState(false)
  const [scope, setScope] = useState({ cycle: "", grade: "", attach: false })
  const cycleGrades = scopeGrades(cyclesList, scope.cycle)
  const documentGrades = scope.grade ? [Number(scope.grade)] : cycleGrades
  const create = useMutation({
    mutationFn: (form: FormData) => {
      const item = {
        code: String(form.get("code")),
        name: String(form.get("name")),
        kind: String(form.get("kind")),
      }
      const cycle = String(form.get("cycle") ?? "")
      const grade = String(form.get("grade") ?? "")
      const pdf = form.get("pdf")
      if (pdf === null) {
        return api(path, token, catalogItem, post({
          ...item, cycle_code: cycle || null, grade_position: grade ? Number(grade) : null,
        }))
      }
      if (!(pdf instanceof File) || !pdf.size) throw new Error("PDF required")
      const query = new URLSearchParams({
        ...item,
        evidence_ref: String(form.get("evidence")),
        level_position: String(form.get("position")),
        analyze_pdf: String(form.has("analyze_pdf")),
      })
      if (cycle) query.set("cycle_code", cycle)
      if (grade) query.set("grade_position", grade)
      return api(path + "/with-regulation?" + query, token, catalogItem, {
        method: "POST",
        headers: { "Content-Type": "application/pdf" },
        body: pdf,
      })
    },
    onSuccess: () => {
      toast.success(t("saved"))
      setCreateOpen(false)
      setScope({ cycle: "", grade: "", attach: false })
      onCreated()
      return cache.invalidateQueries({ queryKey: catalogKey })
    },
    onError: error => toast.error(t(catalogCreateError(error))),
  })
  if (!ready) return null
  return (
    <FormDialog open={createOpen} onOpenChange={(next) => {
      setCreateOpen(next)
      if (!next) {
        create.reset()
        setScope({ cycle: "", grade: "", attach: false })
      }
    }} title={t("catalogCreate")} trigger={t("catalogCreate")} pending={create.isPending}>
      <form onSubmit={event => {
        event.preventDefault()
        create.mutate(new FormData(event.currentTarget))
      }}>
        <FieldGroup className="grid gap-4 sm:grid-cols-2">
          <label className="grid gap-1 text-sm">
            {t("code")}
            <Input name="code" required maxLength={40} />
          </label>
          <label className="grid gap-1 text-sm">
            {t("name")}
            <Input name="name" required minLength={2} maxLength={200} />
          </label>
          <Choice
            name="kind"
            label={t("kind")}
            options={["subject", "course", "specialty"].map((id) => ({
              id,
              label: t(`catalogKind_${id}`),
            }))}
          />
          {cyclesList.length > 0 && (
            <Choice
              name="cycle"
              label={t("catalogCycle")}
              options={cyclesList.map(({ code }) => ({ id: code, label: t(`catalogCycle_${code}`) }))}
              value={scope.cycle}
              onChange={(cycle) => setScope({ ...scope, cycle, grade: "" })}
              placeholder={t("catalogNoCycle")}
              optional
            />
          )}
          {cycleGrades.length > 0 && (
            <Choice
              name="grade"
              label={t("catalogGrade")}
              options={cycleGrades.map((grade) => ({ id: String(grade), label: t("catalogGradeName", { grade }) }))}
              value={scope.grade}
              onChange={(grade) => setScope({ ...scope, grade })}
              placeholder={t("catalogWholeCycle")}
              optional
            />
          )}
          {canPublish && (
            <label className="flex items-center gap-2 text-sm sm:col-span-2">
              <input
                type="checkbox"
                checked={scope.attach}
                onChange={(event) => setScope({ ...scope, attach: event.target.checked })}
              />
              {t("catalogAttachRegulation")}
            </label>
          )}
          {scope.attach && canPublish && (
            <>
              <RegulationFields scopeKey={[scope.cycle, scope.grade].join(":")} grades={documentGrades} />
              <label className="flex items-center gap-2 text-sm sm:col-span-2">
                <input type="checkbox" name="analyze_pdf" defaultChecked />
                {t("planningAnalysis.autoStart")}
              </label>
            </>
          )}
          <PendingButton pending={create.isPending} pendingAction="saving"
            type="submit"
            className="w-fit"

          >
            {t("catalogCreate")}
          </PendingButton>
        </FieldGroup>
      </form>
      {create.isError && <p role="alert" className="text-sm text-destructive">{t(catalogCreateError(create.error))}</p>}
    </FormDialog>
  )
}

function CatalogItem({ path, item, token, canPublish, cycles, catalogKey }: {
  path: string
  item: z.infer<typeof catalogItem>
  token: string
  canPublish: boolean
  cycles: z.infer<typeof catalogCycles>
  catalogKey: string[]
}) {
  const { t } = useTranslation("academic")
  const cache = useQueryClient()
  const [open, setOpen] = useState(false)
  const [tab, setTab] = useState("details")
  const [classification, setClassification] = useState({ cycle: "", grade: "" })
  const endpoint = path + "/" + item.id
  const grades = scopeGrades(cycles, item.cycle_code, item.grade_position)
  const options = scopeGrades(cycles, classification.cycle)
  const save = useMutation({
    mutationFn: (data: FormData) => api(endpoint, token, catalogItem, post({
      code: String(data.get("code")),
      name: String(data.get("name")),
      kind: String(data.get("kind")),
      cycle_code: classification.cycle || null,
      grade_position: classification.grade ? Number(classification.grade) : null,
    }, "PUT")),
    onSuccess: async () => {
      toast.success(t("saved"))
      await cache.invalidateQueries({ queryKey: catalogKey })
    },
  })
  const confirmation = useActionConfirmation()
  const removeItem = useMutation({
    mutationFn: () => api(endpoint, token, z.undefined(), { method: "DELETE" }),
    onSuccess: async () => {
      setOpen(false)
      toast.success(t("catalogItemDeleted"))
      await cache.invalidateQueries({ queryKey: catalogKey })
    },
  })
  const busy = save.isPending || removeItem.isPending
  const error = save.error instanceof ApiError && save.error.detail === "Catalog classification is in use"
    ? "catalogClassificationInUse"
    : catalogCreateError(save.error)

  return <Dialog open={open} onOpenChange={next => {
    if (busy) return
    if (next) {
      setTab("details")
      setClassification({ cycle: item.cycle_code ?? "", grade: item.grade_position?.toString() ?? "" })
      save.reset()
      removeItem.reset()
    }
    setOpen(next)
  }}>
    <DialogTrigger render={<button type="button" className="grid w-full overflow-hidden rounded-xl border bg-card text-left hover:border-input focus-visible:outline-ring" />}>
      <FolioBand tone={item.kind === "course" ? "blue" : item.kind === "specialty" ? "clay" : "jade"}>{item.code}</FolioBand>
      <span className="flex min-w-0 items-center justify-between gap-3 p-4">
        <span className="grid min-w-0 gap-1">
          <span className="wrap-anywhere text-base font-semibold">{item.name}</span>
          <span className="text-sm text-muted-foreground">
            {t("catalogKind_" + item.kind)}
            {item.cycle_code && <> · {t("catalogCycle_" + item.cycle_code)}</>}
            {item.grade_position != null && <> · {t("catalogGradeName", { grade: item.grade_position })}</>}
          </span>
        </span>
        <HugeiconsIcon icon={ArrowRight01Icon} aria-hidden="true" className="size-4 shrink-0 text-primary" />
      </span>
    </DialogTrigger>
    <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-2xl">
      <DialogHeader><DialogTitle className="break-words">{item.name}</DialogTitle></DialogHeader>
      <Tabs value={tab} onValueChange={setTab} className="min-w-0 gap-4">
        <div className="overflow-x-auto pb-1">
          <TabsList variant="line" aria-label={t("organizationCatalog")}>
            <TabsTrigger value="details">{t("catalogItemDetails")}</TabsTrigger>
            <TabsTrigger value="regulation">{t("catalogPlanning")}</TabsTrigger>
            <TabsTrigger value="analysis">{t("planningAnalysis.tab")}</TabsTrigger>
          </TabsList>
        </div>
        <TabsContent value="details" keepMounted>
          <form onSubmit={event => { event.preventDefault(); save.mutate(new FormData(event.currentTarget)) }}>
            <FieldGroup className="grid gap-4 sm:grid-cols-2">
              <label className="grid gap-1 text-sm">{t("code")}<Input name="code" required maxLength={40} defaultValue={item.code} /></label>
              <label className="grid gap-1 text-sm">{t("name")}<Input name="name" required minLength={2} maxLength={200} defaultValue={item.name} /></label>
              <Choice name="kind" label={t("kind")} defaultValue={item.kind}
                options={["subject", "course", "specialty"].map(id => ({ id, label: t("catalogKind_" + id) }))} />
              {cycles.length > 0 && <Choice name="cycle" label={t("catalogCycle")} optional
                placeholder={t("catalogNoCycle")} value={classification.cycle}
                onChange={cycle => setClassification({ cycle, grade: "" })}
                options={cycles.map(({ code }) => ({ id: code, label: t("catalogCycle_" + code) }))} />}
              {options.length > 0 && <Choice name="grade" label={t("catalogGrade")} optional
                placeholder={t("catalogWholeCycle")} value={classification.grade}
                onChange={grade => setClassification(current => ({ ...current, grade }))}
                options={options.map(grade => ({ id: String(grade), label: t("catalogGradeName", { grade }) }))} />}
              {save.isError && <p className="text-sm text-destructive sm:col-span-2" role="alert">{t(error)}</p>}
              {removeItem.isError && <p className="text-sm text-destructive sm:col-span-2" role="alert">
                {t(removeItem.error instanceof ApiError && removeItem.error.status === 409 ? "catalogItemInUse" : "catalogItemDeleteError")}
              </p>}
              <div className="flex flex-wrap justify-between gap-2 border-t pt-3 sm:col-span-2">
                <Button type="button" variant="ghost" className="text-destructive" disabled={busy}
                  onClick={() => confirmation.ask(t("catalogItemDeleteConfirm", { name: item.name }), () => removeItem.mutate(), true)}>
                  {t("catalogItemDelete")}
                </Button>
                <PendingButton type="submit" pending={save.isPending} pendingAction="saving" disabled={busy}>{t("save")}</PendingButton>
              </div>
            </FieldGroup>
          </form>
        </TabsContent>
        <TabsContent value="regulation">
          <Regulations endpoint={endpoint + "/regulations"} token={token} canPublish={canPublish} grades={grades} code={item.code} />
        </TabsContent>
        <TabsContent value="analysis">
          <PlanningAnalysis endpoint={endpoint + "/regulations"} token={token} canPublish={canPublish} />
        </TabsContent>
      </Tabs>
      {confirmation.dialog}
    </DialogContent>
  </Dialog>
}

function Regulations({ endpoint, token, canPublish, grades, code }: {
  endpoint: string
  token: string
  canPublish: boolean
  grades: number[]
  code: string
}) {
  const { t } = useTranslation("academic")
  const cache = useQueryClient()
  const key = ["catalog-regulations", endpoint, token]
  const history = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => api(endpoint, token, z.array(catalogRegulation), { signal }),
    refetchInterval: query => planningIndexPending(query.state.data?.[0]?.index_status) ? 5000 : false,
  })
  const open = useMutation({
    mutationFn: (id: string) => api(`${endpoint}/${id}/source`, token, z.object({ url: z.url() })),
    onSuccess: ({ url }) => window.open(url, "_blank", "noopener,noreferrer"),
  })
  const active = history.data?.[0]
  const [editing, setEditing] = useState(false)
  const confirmation = useActionConfirmation()
  const refresh = () => {
    setEditing(false)
    return Promise.all([
      cache.invalidateQueries({ queryKey: key }),
      cache.invalidateQueries({ queryKey: ["catalog-planning-analysis", endpoint, token] }),
      cache.invalidateQueries({ queryKey: ["catalog-classroom-reference"] }),
      cache.invalidateQueries({ queryKey: ["adopted-regulation"] }),
    ])
  }
  const remove = useMutation({
    mutationFn: (id: string) => api(`${endpoint}/${id}`, token, z.undefined(), { method: "DELETE" }),
    onSuccess: refresh,
    onError: () => toast.error(t("requestError")),
  })
  const publish = useMutation({
    mutationFn: (form: FormData) => {
      const query = new URLSearchParams({
        title: code,
        evidence_ref: String(form.get("evidence")),
      })
      const pdf = form.get("pdf")
      if (active) {
        query.set("replaces", active.id)
        if (!(pdf instanceof File) || !pdf.size) query.set("keep_pdf", "true")
      }
      return api(`${endpoint}/${Number(form.get("position"))}?${query}`, token, catalogRegulation, {
        method: "POST",
        headers: { "Content-Type": "application/pdf" },
        body: pdf instanceof File && pdf.size ? pdf : undefined,
      })
    },
    onSuccess: () => {
      toast.success(t("saved"))
      return refresh()
    },
  })
  const busy = publish.isPending || remove.isPending
  const status = publish.error instanceof ApiError ? publish.error.status : undefined
  const editError = ({
    403: "catalogPlanningForbidden",
    409: "catalogPlanningChanged",
    413: "catalogPlanningTooLarge",
    415: "catalogPlanningInvalidPdf",
    422: "catalogPlanningInvalidFields",
    502: "catalogPlanningStorageError",
    503: "catalogPlanningStorageError",
  } as Record<number, string>)[status ?? 0] ?? "catalogPlanningSaveError"

  return (
    <section className="grid min-w-0 gap-4">
      {history.isPending && <p role="status">{t("loading")}</p>}
      {history.isError && (
        <div className="flex flex-wrap items-center gap-3">
          <p role="alert" className="text-sm text-destructive">{t("catalogPlanningLoadError")}</p>
          <Button variant="outline" size="sm" disabled={history.isFetching} onClick={() => void history.refetch()}>{t("catalogPlanningRetry")}</Button>
        </div>
      )}
      {history.isSuccess && !active && (
        <div className="rounded-lg border bg-muted/30 p-4 text-sm text-muted-foreground">{t("catalogNoPlanning")}</div>
      )}
      {active && !editing && (
        <div className="min-w-0 overflow-hidden rounded-lg border bg-card">
          <div className="grid gap-3 p-4 sm:p-5">
            <div>
              <p className="text-xs text-muted-foreground">PDF · v{active.number}{active.level_position > 0
                ? ` · ${t("catalogGradeName", { grade: active.level_position })}`
                : grades.length ? ` · ${t("catalogWholeCycle")}` : ""}</p>
              <h3 className="mt-1 break-words text-base font-semibold">{code}</h3>
              <p role="status" className="mt-2 text-sm text-muted-foreground">{t(`planningIndex.${active.index_status}`)}</p>
            </div>
            <div className="min-w-0">
              <p className="text-xs text-muted-foreground">{t("catalogEvidence")}</p>
              <p className="text-sm [overflow-wrap:anywhere]">{active.evidence_ref}</p>
            </div>
            {open.isError && <p role="alert" className="text-sm text-destructive">{t("catalogPlanningOpenError")}</p>}
          </div>
          <div className="flex flex-wrap items-center gap-2 border-t px-4 py-3 sm:px-5">
            <PendingButton pending={open.isPending} type="button" size="sm" disabled={open.isPending || busy} onClick={() => open.mutate(active.id)}>
              {t(open.isPending ? "loading" : "catalogOpenPlanning")}
            </PendingButton>
            {canPublish && <>
              <Button type="button" size="sm" variant="outline" disabled={busy} onClick={() => { publish.reset(); setEditing(true) }}>
                {t("catalogEditPlanning")}
              </Button>
              <Button type="button" size="sm" variant="ghost" className="text-destructive sm:ml-auto" disabled={busy}
                onClick={() => confirmation.ask(t("catalogRemovePlanningConfirm"), () => remove.mutate(active.id), true)}>
                {t("catalogRemovePlanning")}
              </Button>
            </>}
          </div>
        </div>
      )}
      {canPublish && history.isSuccess && (!active || editing) && (
        <form className="grid min-w-0 gap-4 rounded-lg border bg-card p-4 sm:p-5" onSubmit={(event) => {
          event.preventDefault()
          const form = event.currentTarget
          const data = new FormData(form)
          confirmation.ask(t("catalogRegulationHelp"), () => publish.mutate(data, { onSuccess: () => form.reset() }))
        }}>
          <header>
            <h3 className="font-semibold">{t(active ? "catalogEditPlanning" : "catalogUploadPlanning")}</h3>
            <p className="mt-1 break-words text-sm font-medium">{t("code")}: {code}</p>
            <p className="mt-1 text-sm text-muted-foreground">{t("catalogPlanningHelp")}</p>
          </header>
          <FieldGroup className="grid min-w-0 gap-4 sm:grid-cols-2">
            <RegulationFields grades={grades} existing={active} />
          </FieldGroup>
          {publish.isError && <p role="alert" className="text-sm text-destructive">{t(editError)}</p>}
          <div className="flex flex-wrap justify-end gap-2 border-t pt-3">
            {active && <Button type="button" variant="outline" disabled={busy} onClick={() => { publish.reset(); setEditing(false) }}>{t("catalogCancelEdit")}</Button>}
            <PendingButton pending={publish.isPending} pendingAction="publishing" type="submit" disabled={busy}>{t(publish.isPending ? "saving" : active ? "save" : "catalogUploadPlanning")}</PendingButton>
          </div>
        </form>
      )}
      {confirmation.dialog}
    </section>
  )
}

function RegulationFields({ grades, scopeKey, existing }: { grades: number[]; scopeKey?: string; existing?: z.infer<typeof catalogRegulation> }) {
  const { t } = useTranslation("academic")
  return (
    <>
      <label className="grid min-w-0 gap-1 text-sm">
        {t("catalogEvidence")}
        <Input name="evidence" defaultValue={existing?.evidence_ref} required minLength={3} maxLength={1000} />
      </label>
      {existing ? <input type="hidden" name="position" value={existing.level_position} /> : <CatalogDocumentScope key={scopeKey} grades={grades} />}
      <label className="grid min-w-0 gap-1 text-sm sm:col-span-2">
        {existing ? t("catalogPlanningReplacePdf") : "PDF"}
        <Input name="pdf" type="file" accept="application/pdf,.pdf" required={!existing} />
        {existing && <span className="text-xs text-muted-foreground">{t("catalogPlanningKeepPdf")}</span>}
      </label>
      <label className="flex items-start gap-2 text-sm sm:col-span-2">
        <input name="confirm" type="checkbox" required />
        {t("catalogConfirmRegulation")}
      </label>
    </>
  )
}
