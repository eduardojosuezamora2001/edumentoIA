import { useState } from "react"
import { PendingButton } from "../../components/PendingButton"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { toast } from "sonner"
import { useActionConfirmation } from "../../components/WorkspaceUI"
import { api, ApiError } from "../../services/http"
import { Choice } from "./CatalogScopeFields"
import { post } from "./catalog-contract"

const interval = z.object({ start_minute: z.number(), end_minute: z.number() })
const block = interval.extend({ id: z.guid(), assignment_id: z.guid(), weekday: z.number() })
const kind = z.enum(["class", "break", "lunch", "dismissal"])
const templateRow = interval.extend({ id: z.guid(), kind })
const template = z.object({ rows: z.array(templateRow) })
const schedule = template.extend({
  targets: z.array(z.object({ id: z.guid(), group_id: z.guid(), subject: z.string(),
    code: z.string(), teacher: z.string().nullable(), membership_id: z.guid(),
    starts_on: z.string(), ends_on: z.string(), section_ids: z.array(z.guid()),
    section_labels: z.array(z.string()) })),
  blocks: z.array(block),
})
type Row = z.infer<typeof templateRow>
type Slot = z.infer<typeof interval> & { weekday: number }
type Target = z.infer<typeof schedule>["targets"][number]
const weekdays = [0, 1, 2, 3, 4]
const minutes = (time: string) => {
  const [hour, minute] = time.split(":").map(Number)
  return hour * 60 + minute
}
const timeLabel = (value: number) => [Math.floor(value / 60), value % 60].map(part => String(part).padStart(2, "0")).join(":")
const timeKey = (row: z.infer<typeof interval>) => `${row.start_minute}-${row.end_minute}`
const sameTime = (a: Slot, b: Slot) => a.weekday === b.weekday
  && a.start_minute < b.end_minute && b.start_minute < a.end_minute

function scheduleConflict(slot: Slot, existing: Slot, selected: Target, other: Target) {
  return sameTime(slot, existing) && selected.starts_on <= other.ends_on && other.starts_on <= selected.ends_on
    && (selected.membership_id === other.membership_id || selected.group_id === other.group_id
      || selected.section_ids.some(id => other.section_ids.includes(id)))
}

function newRow(start: number): Row {
  return { id: crypto.randomUUID(), kind: "class", start_minute: start, end_minute: start + 45 }
}

export function WeeklySchedule({ institution, token, manage = false, oversight }: {
  institution: string; token: string; manage?: boolean; oversight?: string
}) {
  const { t, i18n } = useTranslation("academic")
  const cache = useQueryClient()
  const confirmation = useActionConfirmation()
  const [scope, setScope] = useState("")
  const [subject, setSubject] = useState("")
  const [search, setSearch] = useState("")
  const [target, setTarget] = useState("")
  const [draft, setDraft] = useState<Row[] | null>(null)
  const editing = draft !== null
  const key = ["weekly-schedule", institution, token, manage, oversight]
  const path = oversight ? `/organizations/${oversight}/academic-oversight/centers/${institution}/schedule`
    : `/institutions/${institution}/academic-catalog/schedule`
  const query = useQuery({ queryKey: key, queryFn: () => api(path + (manage ? "?manage=true" : ""), token, schedule) })
  async function refresh() {
    await cache.invalidateQueries({ queryKey: ["weekly-schedule", institution] })
    toast.success(t("saved"))
  }
  const create = useMutation({ mutationFn: (slot: Slot & { assignment_id: string }) => api(path, token, block, post(slot)), onSuccess: refresh })
  const remove = useMutation({ mutationFn: (id: string) => api(`${path}/${id}`, token, z.undefined(), { method: "DELETE" }), onSuccess: refresh })
  const saveTemplate = useMutation({
    mutationFn: (rows: Row[]) => api(`${path}/template`, token, template, { ...post({ rows }), method: "PUT" }),
    onSuccess: async () => { await refresh(); setDraft(null) },
  })
  if (query.isPending) return <p role="status">{t("loading")}</p>
  if (query.isError) return <p role="alert">{t("requestError")}</p>

  const data = query.data
  const targets = new Map(data.targets.map(item => [item.id, item]))
  const scopes = new Map<string, string>()
  for (const item of data.targets) {
    if (item.section_ids.length) item.section_ids.forEach((id, index) => scopes.set(id, item.section_labels[index] || item.code))
    else scopes.set(item.group_id, item.code)
  }
  const currentScope = scopes.has(scope) ? scope : scopes.keys().next().value
  const scoped = data.targets.filter(item => (!manage && !oversight)
    || item.section_ids.includes(currentScope ?? "") || item.group_id === currentScope)
  const scopedIds = new Set(scoped.map(item => item.id))
  const visible = data.blocks.filter(item => scopedIds.has(item.assignment_id))
  const subjects = Array.from(new Set(scoped.map(item => item.subject))).sort((a, b) => a.localeCompare(b, i18n.language))
  const normalize = (value: string) => value.toLocaleLowerCase(i18n.language).normalize("NFD").replace(/\p{M}/gu, "")
  const choices = scoped.filter(item => (!subject || item.subject === subject)
    && normalize(`${item.teacher ?? ""} ${item.subject}`).includes(normalize(search.trim())))
  const selected = choices.find(item => item.id === target)
  const rows = new Map(data.rows.map(row => [timeKey(row), row]))
  for (const item of visible) {
    const key = timeKey(item)
    if (!rows.has(key)) rows.set(key, { ...item, id: key, kind: "class" })
  }
  const grid = draft ?? Array.from(rows.values()).sort((a, b) => a.start_minute - b.start_minute || a.end_minute - b.end_minute)
  const templateIds = new Set(data.rows.map(row => row.id))
  const days = Array.from(new Set([...weekdays, ...data.blocks.map(item => item.weekday)])).sort()
  const pending = create.isPending || remove.isPending || saveTemplate.isPending
  const error = (editing ? saveTemplate.error : null) ?? create.error ?? remove.error
  const dayLabel = (day: number) => new Intl.DateTimeFormat(i18n.language, { weekday: "long", timeZone: "UTC" })
    .format(new Date(Date.UTC(2026, 0, 5 + day)))

  return <section className="grid gap-4" onKeyDown={event => { if (event.key === "Escape") setTarget("") }}>
    <header className="flex flex-wrap items-end justify-between gap-3">
      <h3 className="text-lg font-semibold">{t("scheduleTitle")}</h3>
      {(manage || oversight) && <div className="flex flex-wrap items-end gap-3">
        <Choice name="schedule-scope" label={t("scheduleScope")} value={currentScope ?? ""}
          options={Array.from(scopes, ([id, label]) => ({ id, label }))}
          onChange={value => { setScope(value); setSubject(""); setTarget("") }} />
        {manage && <Button type="button" variant="outline" disabled={editing || pending}
          onClick={() => setDraft(data.rows.length ? data.rows : [newRow(480), newRow(525)])}>{t("scheduleEditTemplate")}</Button>}
      </div>}
    </header>
    {draft && <div className="grid gap-2">
      <p className="text-sm text-muted-foreground">{t("scheduleSharedHelp")}</p>
      <form id="schedule-template" className="flex flex-wrap gap-2" onSubmit={event => {
        event.preventDefault()
        if (!pending) saveTemplate.mutate(draft)
      }}>
        <Button type="button" variant="outline" disabled={pending || draft.length >= 40} onClick={() => {
          const start = Math.min(Math.max(...draft.map(row => row.end_minute).filter(Number.isFinite), 480), 1395)
          setDraft([...draft, newRow(start)])
        }}>{t("scheduleAdd")}</Button>
        <PendingButton type="submit" pending={saveTemplate.isPending} pendingAction="saving" disabled={pending}>{t("scheduleSaveTemplate")}</PendingButton>
        <Button type="button" variant="ghost" disabled={pending} onClick={() => { saveTemplate.reset(); setDraft(null) }}>{t("scheduleCancel")}</Button>
      </form>
    </div>}
    {error && <p role="alert">{error instanceof ApiError && error.status === 409
      ? t(editing ? "scheduleTemplateConflict" : "scheduleConflict")
      : editing && error instanceof ApiError && error.status === 422 ? t("scheduleInvalidTemplate") : t("requestError")}</p>}
    <div className="grid min-w-0 items-start gap-4 xl:grid-cols-[minmax(0,1fr)_15rem]">
      <div className="min-w-0 overflow-x-auto rounded-xl border bg-card">
        {grid.length ? <table className="w-full min-w-[640px] border-collapse text-sm">
          <caption className="sr-only">{t("scheduleTitle")}</caption>
          <thead className="bg-muted/60"><tr>
            <th scope="col" className="px-3 py-3 text-left">{t("scheduleTime")}</th>
            {days.map(day => <th key={day} scope="col" className="border-l px-2 py-3 text-left capitalize">{dayLabel(day)}</th>)}
          </tr></thead>
          <tbody>{grid.map((row, index) => <tr key={row.id} className="border-t">
            <th scope="row" className="w-20 px-3 py-2 text-left align-top tabular-nums">
              {draft ? <fieldset className="grid w-32 gap-1" disabled={pending}>
                <legend className="sr-only">{t("scheduleRow", { count: index + 1 })}</legend>
                {(["start_minute", "end_minute"] as const).map((field, column) => <Input key={field}
                  aria-label={t(column ? "scheduleEnd" : "scheduleStart")}
                  type={row[field] === 1440 ? "text" : "time"} form="schedule-template" required
                  value={Number.isFinite(row[field]) ? timeLabel(row[field]) : ""}
                  onChange={event => setDraft(draft.map(item => item.id === row.id
                    ? { ...item, [field]: minutes(event.target.value) } : item))} />)}
                <Choice name={row.id} label={t("scheduleKind")} value={row.kind}
                  options={kind.options.map(id => ({ id, label: t(`scheduleKinds.${id}`) }))}
                  onChange={value => { if (value) setDraft(draft.map(item => item.id === row.id ? { ...item, kind: kind.parse(value) } : item)) }} />
                <Button type="button" variant="ghost" size="sm" disabled={draft.length === 1}
                  onClick={() => setDraft(draft.filter(item => item.id !== row.id))}>{t("delete")}</Button>
              </fieldset> : <>
                <span className="block">{timeLabel(row.start_minute)}</span>
                <span className="font-normal text-muted-foreground">{timeLabel(row.end_minute)}</span>
              </>}
            </th>
            {days.map(weekday => {
              const slot = { weekday, start_minute: row.start_minute, end_minute: row.end_minute }
              const original = editing ? data.rows.find(item => item.id === row.id) ?? row : row
              const entries = visible.filter(item => item.weekday === weekday && timeKey(item) === timeKey(original))
              const assignable = manage && !editing && row.kind === "class" && templateIds.has(row.id)
              const blocked = !!selected && data.blocks.some(item => {
                const other = targets.get(item.assignment_id)
                return other && scheduleConflict(slot, item, selected, other)
              })
              function assign() {
                if (assignable && selected && !blocked && !pending) create.mutate({ ...slot, assignment_id: selected.id })
              }
              const label = t("scheduleCell", { day: dayLabel(weekday), time: timeLabel(row.start_minute),
                status: t(blocked ? "scheduleUnavailable" : "scheduleAvailable") })
              return <td key={weekday} className="min-w-24 border-l p-1.5 align-top" onDragOver={event => {
                if (assignable && selected && !blocked && !pending) event.preventDefault()
              }} onDrop={event => {
                if (selected && event.dataTransfer.getData("application/x-edumentor-assignment") === selected.id) {
                  event.preventDefault()
                  assign()
                }
              }}>
                {row.kind !== "class" && <div className="rounded-md bg-muted p-2 text-muted-foreground">{t(`scheduleKinds.${row.kind}`)}</div>}
                {entries.map(item => {
                  const assignment = targets.get(item.assignment_id)
                  return <div key={item.id} className="mb-1 rounded-md border border-primary/20 bg-primary/5 p-2 last:mb-0">
                    <span className="block font-medium">{assignment?.subject}</span>
                    <span className="block text-xs text-muted-foreground">{manage || oversight ? assignment?.teacher ?? assignment?.code : assignment?.code}</span>
                    {manage && <Button variant="ghost" size="sm" type="button" disabled={pending}
                      onClick={() => confirmation.ask(t("confirmDelete"), () => remove.mutate(item.id), true)}>{t("delete")}</Button>}
                  </div>
                })}
                {assignable && selected && <button type="button" aria-label={label}
                  disabled={blocked || pending} onClick={assign}
                  className={blocked ? "min-h-9 w-full rounded-md border border-destructive/30 bg-destructive/10 px-1 text-xs text-destructive" : "min-h-9 w-full rounded-md border border-success/40 bg-success/10 px-1 text-xs text-success"}>
                  {t(blocked ? "scheduleUnavailable" : "scheduleAvailable")}
                </button>}
                {row.kind === "class" && !entries.length && (!assignable || !selected) && <div className="min-h-12 rounded-md border border-dashed" />}
              </td>
            })}
          </tr>)}</tbody>
        </table> : <p className="p-4 text-sm text-muted-foreground" role="status">{t("scheduleEmpty")}</p>}
      </div>
      {manage && <aside className="order-first grid gap-3 rounded-xl border bg-card p-3 xl:order-none">
        <h4 className="font-semibold">{t("scheduleTeachers")}</h4>
        <p className="text-sm text-muted-foreground">{t(data.rows.length ? "schedulePlacementHelp" : "scheduleSetupHelp")}</p>
        <Input aria-label={t("scheduleSearchTeacher")} placeholder={t("scheduleSearchTeacher")}
          value={search} onChange={event => { setSearch(event.target.value); setTarget("") }} />
        <Choice name="schedule-subject" label={t("scheduleFilterSubject")} value={subject} optional
          placeholder={t("scheduleAllSubjects")} options={subjects.map(value => ({ id: value, label: value }))}
          onChange={value => { setSubject(value); setTarget("") }} />
        <div className="grid max-h-[34rem] gap-2 overflow-y-auto">
          {choices.map(item => <button key={item.id} type="button" aria-pressed={item.id === selected?.id}
            className="grid gap-0.5 rounded-lg border p-2 text-left text-sm hover:bg-muted aria-pressed:border-primary aria-pressed:bg-primary/10"
            draggable={!!data.rows.length && !editing && !pending} disabled={!data.rows.length || editing || pending}
            onClick={() => { create.reset(); setTarget(item.id === target ? "" : item.id) }}
            onDragStart={event => {
              event.dataTransfer.effectAllowed = "copy"
              event.dataTransfer.setData("application/x-edumentor-assignment", item.id)
              create.reset()
              setTarget(item.id)
            }} onDragEnd={() => setTarget("")}>
            <span className="font-medium">{item.teacher ?? item.code}</span>
            <span className="text-xs text-muted-foreground">{item.subject} · {item.code}</span>
          </button>)}
          {!choices.length && <p className="text-sm text-muted-foreground">{t("scheduleNoTeachers")}</p>}
        </div>
      </aside>}
    </div>
    {confirmation.dialog}
  </section>
}
