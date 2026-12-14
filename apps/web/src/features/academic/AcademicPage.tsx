import { PendingButton } from "../../components/PendingButton"
import { toast } from "sonner"
import { FormDialog, PageHeading, useActionConfirmation } from "../../components/WorkspaceUI"
import { SchoolYearClosure } from "./SchoolYearClosure"
import { useState, type FormEvent } from "react"
import { Link, NavLink, useParams } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Button } from "@workspace/ui/components/button"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { useAuth } from "../auth/provider"
import { api, ApiError } from "../../services/http"
import { staffSchema } from "../../services/institutional"
import {
  fields,
  inputSchemas,
  isResource,
  recordSchema,
  resources,
  type AcademicRecord,
  type Resource,
} from "./config"

const inputClass =
  "min-h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
const listSchema = z.array(recordSchema)

function ErrorNotice({ error }: { error: unknown }) {
  const { t } = useTranslation("academic")
  if (!error) return null
  const key =
    error instanceof ApiError && error.status === 403
      ? "forbidden"
      : "requestError"
  return (
    <p role="alert" className="text-sm text-destructive">
      {t(key)}
    </p>
  )
}

function ReferenceField({
  institutionId,
  token,
  reference,
  value,
  onChange,
  label,
  optional,
}: {
  institutionId: string
  token: string
  reference: Resource | "staff"
  value: string
  onChange: (value: string) => void
  label: string
  optional?: boolean
}) {
  const { t } = useTranslation("academic")
  const choices = useQuery({
    queryKey: ["academic-reference", institutionId, reference],
    queryFn: async () =>
      reference === "staff"
        ? await api(
            `/institutions/${institutionId}/staff`,
            token,
            z.array(staffSchema)
          )
        : await api(
            `/institutions/${institutionId}/academic/${reference}?limit=100`,
            token,
            listSchema
          ),
  })
  const rows = (choices.data ?? []) as {
    id: string
    name?: unknown
    code?: unknown
    user_id?: unknown
  }[]
  return (
    <label className="flex flex-col gap-1 text-sm">
      {label}
      <select
        className={inputClass}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        required={!optional}
        aria-invalid={choices.isError}
      >
        <option value="">
          {choices.isPending ? t("loading") : t(optional ? "notSet" : "select")}
        </option>
        {rows.map((row) => (
          <option key={row.id} value={row.id}>
            {String(row.name || row.code || row.user_id || row.id)}
          </option>
        ))}
      </select>
      {choices.isError && (
        <span className="text-destructive">{t("referencesError")}</span>
      )}
    </label>
  )
}

function ResourceForm({
  institutionId,
  token,
  resource,
  edit,
  onSaved,
  onCancel,
}: {
  institutionId: string
  token: string
  resource: Resource
  edit: AcademicRecord | null
  onSaved: () => void
  onCancel: () => void
}) {
  const { t } = useTranslation("academic")
  const queryClient = useQueryClient()
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(
      fields[resource].map((field) => [
        field.key,
        String(edit?.[field.key] ?? (field.optional ? "" : field.options?.[0]) ?? ""),
      ])
    )
  )
  const [invalid, setInvalid] = useState(false)
  const confirmation = useActionConfirmation()
  const save = useMutation({
    mutationFn: (data: unknown) =>
      api(
        `/institutions/${institutionId}/academic/${resource}${edit ? `/${edit.id}` : ""}`,
        token,
        recordSchema,
        { method: edit ? "PUT" : "POST", body: JSON.stringify(data) }
      ),
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: ["academic", institutionId, resource],
      })
      await queryClient.invalidateQueries({
        queryKey: ["academic-reference", institutionId, resource],
      })
      toast.success(t("saved"))
      onSaved()
    },
  })
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const raw = Object.fromEntries(
      fields[resource].map((field) => [
        field.key,
        field.kind === "number"
          ? Number(values[field.key])
          : field.optional && !values[field.key]
            ? null
            : values[field.key],
      ])
    )
    const parsed = inputSchemas[resource].safeParse(raw)
    setInvalid(!parsed.success)
    if (parsed.success) {
      const nextStatus = raw.status
      if (
        edit &&
        (nextStatus === "archived" || nextStatus === "closed") &&
        nextStatus !== edit.status
      ) {
        confirmation.ask(t("confirmState"), () => save.mutate(parsed.data))
        return
      }
      save.mutate(parsed.data)
    }
  }
  return (
    <>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        {fields[resource].map((field) =>
          field.reference ? (
            <ReferenceField
              key={field.key}
              institutionId={institutionId}
              token={token}
              reference={field.reference}
              value={values[field.key] ?? ""}
              onChange={(value) =>
                setValues((current) => ({ ...current, [field.key]: value }))
              }
              label={t(field.key)}
              optional={field.optional}
            />
          ) : (
            <label key={field.key} className="flex flex-col gap-1 text-sm">
              {t(field.key)}
              {field.options ? (
                <select
                  className={inputClass}
                  value={values[field.key] ?? ""}
                  onChange={(event) =>
                    setValues((current) => ({
                      ...current,
                      [field.key]: event.target.value,
                    }))
                  }
                >
                  {field.optional && <option value="">{t("notSet")}</option>}
                  {field.options.map((option) => (
                    <option key={option} value={option}>
                      {t(`value_${option}`)}
                    </option>
                  ))}
                </select>
              ) : (
                <input
                  className={inputClass}
                  type={
                    field.kind === "number"
                      ? "number"
                      : field.kind === "date"
                        ? "date"
                        : "text"
                  }
                  min={field.kind === "number" ? 1 : undefined}
                  required={field.key !== "description"}
                  value={values[field.key] ?? ""}
                  onChange={(event) =>
                    setValues((current) => ({
                      ...current,
                      [field.key]: event.target.value,
                    }))
                  }
                />
              )}
            </label>
          )
        )}
        <div className="flex items-end gap-2 sm:col-span-2">
          <PendingButton pending={save.isPending} pendingAction="saving" type="submit">
            {save.isPending ? t("saving") : t("save")}
          </PendingButton>
          {edit && (
            <Button type="button" variant="outline" onClick={onCancel}>
              {t("cancel")}
            </Button>
          )}
        </div>
      </form>
      {invalid && (
        <p role="alert" className="mt-3 text-sm text-destructive">
          {t("validationError")}
        </p>
      )}
      <ErrorNotice error={save.error} />
      {confirmation.dialog}
    </>
  )
}

function ResourceScreen({
  institutionId,
  resource,
  token,
}: {
  institutionId: string
  resource: Resource
  token: string
}) {
  const { t } = useTranslation("academic")
  const queryClient = useQueryClient()
  const [page, setPage] = useState(0)
  const [search, setSearch] = useState("")
  const [status, setStatus] = useState("")
  const [edit, setEdit] = useState<AcademicRecord | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const confirmation = useActionConfirmation()
  function closeForm() {
    setFormOpen(false)
    setEdit(null)
  }
  const [endSuccess, setEndSuccess] = useState(false)
  const [deleteSuccess, setDeleteSuccess] = useState(false)
  const limit = 20
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(page * limit),
  })
  if (search) params.set("search", search)
  if (status) params.set("status", status)
  const list = useQuery({
    queryKey: ["academic", institutionId, resource, page, search, status],
    queryFn: () =>
      api(
        `/institutions/${institutionId}/academic/${resource}?${params}`,
        token,
        listSchema
      ),
  })
  const end = useMutation({
    mutationFn: (id: string) =>
      api(
        `/institutions/${institutionId}/academic/teaching-assignments/${id}/end`,
        token,
        recordSchema,
        { method: "POST" }
      ),
    onSuccess: async () => {
      setEndSuccess(true)
      toast.success(t("assignmentEnded"))
      await queryClient.invalidateQueries({
        queryKey: ["academic", institutionId, resource],
      })
    },
  })
  const remove = useMutation({
    mutationFn: (id: string) =>
      api(
        `/institutions/${institutionId}/academic/${resource}/${id}`,
        token,
        z.void(),
        { method: "DELETE" }
      ),
    onSuccess: async () => {
      setDeleteSuccess(true)
      toast.success(t("deleted"))
      setEdit(null)
      await queryClient.invalidateQueries({
        queryKey: ["academic", institutionId, resource],
      })
    },
  })
  const visibleFields = fields[resource].slice(0, 4)
  const searchable = fields[resource].some(
    (field) => field.key === "code" || field.key === "name"
  )
  const hasStatus = fields[resource].some((field) => field.key === "status")
  return (
    <>
      <Link className="w-fit text-sm underline underline-offset-4" to={`/institutions/${institutionId}`}>{t("backInstitution")}</Link>
      <PageHeading title={t(resource)} description={t("institutionScope")} action={
        <FormDialog open={formOpen} onOpenChange={(open) => { if (open) setFormOpen(true); else closeForm() }} title={edit ? t("edit") : t("create")} trigger={t("create")}>
          <ResourceForm
            key={edit?.id ?? "new"}
            institutionId={institutionId}
            token={token}
            resource={resource}
            edit={edit}
            onSaved={closeForm}
            onCancel={closeForm}
          />
        </FormDialog>
      } />
      <nav
        aria-label={t("academicNavigation")}
        className="flex flex-wrap gap-2 border-b border-border pb-3"
      >
        <Link
          to={`/institutions/${institutionId}/academic-catalog`}
          className="rounded px-2 py-1 text-sm font-medium underline hover:bg-muted"
        >
          {t("institutionCatalog")}
        </Link>
        {resources.map((item) => (
          <NavLink
            key={item}
            to={`/institutions/${institutionId}/academic/${item}`}
            className={({ isActive }) =>
              `rounded px-2 py-1 text-sm ${isActive ? "bg-muted font-medium" : "hover:bg-muted"}`
            }
          >
            {t(item)}
          </NavLink>
        ))}
      </nav>
      {resource === "periods" && <SchoolYearClosure institution={institutionId} token={token} />}
      <section className="rounded-lg border border-border bg-card p-5">
        <div className="mb-4 flex flex-wrap gap-3">
          {searchable && (
            <label className="flex-1 text-sm">
              {t("search")}
              <input
                className={inputClass}
                type="search"
                value={search}
                onChange={(event) => {
                  setPage(0)
                  setSearch(event.target.value)
                }}
              />
            </label>
          )}
          {hasStatus && (
            <label className="text-sm">
              {t("filterStatus")}
              <select
                className={inputClass}
                value={status}
                onChange={(event) => {
                  setPage(0)
                  setStatus(event.target.value)
                }}
              >
                <option value="">{t("all")}</option>
                {[
                  "draft",
                  "planned",
                  "active",
                  "unavailable",
                  "archived",
                  "closed",
                  "ended",
                ].map((value) => (
                  <option key={value} value={value}>
                    {t(`value_${value}`)}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
        {list.isPending ? (
          <p role="status">{t("loading")}</p>
        ) : list.isError ? (
          <ErrorNotice error={list.error} />
        ) : list.data.length === 0 ? (
          <p role="status" className="text-sm text-muted-foreground">
            {t("empty")}
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[540px] text-left text-sm">
              <thead className="text-muted-foreground">
                <tr>
                  {visibleFields.map((field) => (
                    <th
                      key={field.key}
                      scope="col"
                      className="border-b border-border py-2 pr-4 font-medium"
                    >
                      {t(field.key)}
                    </th>
                  ))}
                  <th
                    scope="col"
                    className="border-b border-border py-2 font-medium"
                  >
                    {t("actions")}
                  </th>
                </tr>
              </thead>
              <tbody>
                {list.data.map((row) => (
                  <tr
                    key={row.id}
                    className="border-b border-border last:border-0"
                  >
                    {visibleFields.map((field) => (
                      <td
                        key={field.key}
                        className="max-w-48 truncate py-3 pr-4"
                        title={String(row[field.key] ?? "")}
                      >
                        {String(row[field.key] ?? "—")}
                      </td>
                    ))}
                    <td className="flex gap-2 py-2">
                      {resource === "groups" && (
                        <Link
                          className="inline-flex min-h-9 items-center rounded-md border border-border px-3 text-sm underline"
                          to={`/institutions/${institutionId}/classrooms/${row.id}/insights?section=analytics`}
                        >
                          {t("groupAnalytics")}
                        </Link>
                      )}
                      {resource === "teaching-assignments" ? (
                        row.status === "active" && (
                          <PendingButton pending={end.isPending}
                            type="button"
                            variant="outline"
                            size="sm"

                            onClick={() => {
                              confirmation.ask(t("confirmEnd"), () => end.mutate(row.id))
                            }}
                          >
                            {t("end")}
                          </PendingButton>
                        )
                      ) : (
                        <>
                          {resource !== "program-subjects" && (
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => { setEdit(row); setFormOpen(true) }}
                            >
                              {t("edit")}
                            </Button>
                          )}
                          <PendingButton pending={remove.isPending}
                            type="button"
                            variant="outline"
                            size="sm"

                            onClick={() => {
                              confirmation.ask(t("confirmDelete"), () => remove.mutate(row.id), true)
                            }}
                          >
                            {t("delete")}
                          </PendingButton>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="mt-4 flex items-center justify-between gap-3 text-sm">
          <Button
            type="button"
            variant="outline"
            disabled={page === 0}
            onClick={() => setPage(page - 1)}
          >
            {t("previous")}
          </Button>
          <span>{t("page", { count: page + 1 })}</span>
          <Button
            type="button"
            variant="outline"
            disabled={!list.data || list.data.length < limit}
            onClick={() => setPage(page + 1)}
          >
            {t("next")}
          </Button>
        </div>
        <ErrorNotice error={end.error} />
        <ErrorNotice error={remove.error} />
        {endSuccess && <p role="status">{t("assignmentEnded")}</p>}
        {deleteSuccess && <p role="status">{t("deleted")}</p>}
      </section>
      {confirmation.dialog}
    </>
  )
}

export function AcademicPage() {
  const { institutionId, resource } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("academic")
  if (
    !institutionId ||
    !z.guid().safeParse(institutionId).success ||
    !isResource(resource) ||
    !session
  )
    return <p role="alert">{t("invalidRoute")}</p>
  return (
    <ResourceScreen
      key={`${institutionId}:${resource}`}
      institutionId={institutionId}
      resource={resource}
      token={session.user.id}
    />
  )
}

export function MyGroupsPage() {
  const { institutionId } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("academic")
  const valid =
    !!institutionId && z.guid().safeParse(institutionId).success && !!session
  const groups = useQuery({
    queryKey: ["my-groups", institutionId],
    enabled: valid,
    queryFn: () =>
      api(
        `/institutions/${institutionId}/my-groups`,
        session!.user.id,
        listSchema
      ),
  })
  return (
    <>
      <h1 className="text-2xl font-semibold">{t("myGroups")}</h1>
      {!valid ? (
        <p role="alert">{t("invalidRoute")}</p>
      ) : groups.isPending ? (
        <p role="status">{t("loading")}</p>
      ) : groups.isError ? (
        <ErrorNotice error={groups.error} />
      ) : groups.data.length === 0 ? (
        <p role="status">{t("emptyGroups")}</p>
      ) : (
        <ul className="divide-y divide-border rounded-lg border border-border bg-card px-5">
          {groups.data.map((group) => (
            <li key={group.id} className="py-3">
              <Link className="font-medium underline" to={`/institutions/${institutionId}/classrooms/${group.id}`}>{String(group.code)}</Link>
              <span className="ml-3 text-sm text-muted-foreground">
                {t("capacity")}: {String(group.capacity)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
