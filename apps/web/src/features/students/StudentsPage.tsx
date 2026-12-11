import { useStudentSearchLevels } from "./useStudentSearchLevels"
import { MoreVerticalIcon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"
import { DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuTrigger } from "@workspace/ui/components/dropdown-menu"
import { PendingButton } from "../../components/PendingButton"
import { StatusBadge } from "../../components/StatusBadge"
import { FilterHeading, FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { toast } from "sonner"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { FormDialog, PageHeading, useActionConfirmation } from "../../components/WorkspaceUI"
import { useId, useState, type ComponentProps, type FormEvent } from "react"
import { Link, useParams } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Button } from "@workspace/ui/components/button"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { useAuth } from "../auth/provider"
import { accountProfileOptions } from "../auth/AccountProfile"
import { api, ApiError } from "../../services/http"
import { recordSchema } from "../academic/config"
import { GroupTransfer } from "./GroupTransfer"
import { GuardianPanel } from "./GuardianPanel"
import { StudentSections } from "./StudentSections"
import { HistoryPanel } from "./HistoryPanel"
import { StudentEditPanel } from "./StudentEditPanel"
import { ConductHistory, ConductReportDialog } from "./ConductReports"
import { IssueCredentialDialog } from "./IssueCredentialDialog"

const studentSchema = z.object({ id: z.guid(), display_name: z.string(), status: z.string(), linked_user_id: z.guid().nullable() })
const enrollmentSchema = z.object({ id: z.guid(), record_id: z.guid(), group_id: z.guid(), status: z.string(), started_at: z.string(), ended_at: z.string().nullable(), manual_origin: z.enum(["direct", "special"]).nullish() })
const inputClass = "min-h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"

function ErrorNotice({ error }: { error: unknown }) {
  const { t } = useTranslation("students")
  if (!error) return null
  const key = error instanceof ApiError ? `error_${error.status}` : "requestError"
  return <p role="alert" className="text-sm text-destructive">{t(key, { defaultValue: t("requestError") })}</p>
}

export function StudentsPage() {
  const { institutionId } = useParams()
  const { session } = useAuth()
  const account = useQuery(accountProfileOptions(session?.user.id ?? ""))
  const canEditRecords = account.data?.scopes.some(scope =>
    scope.scope === "institution" && scope.id === institutionId && scope.status === "active" &&
    scope.roles.includes("administrator")) ?? false
  const { t } = useTranslation("students")
  const queryClient = useQueryClient()
  const [createOpen, setCreateOpen] = useState(false)
  const [ticket, setTicket] = useState<z.infer<typeof studentSchema> | null>(null)
  const [credential, setCredential] = useState<z.infer<typeof studentSchema> | null>(null)
  const [tab, setTab] = useState("list")
  const confirmation = useActionConfirmation()
  const [name, setName] = useState("")
  const [linkedUser, setLinkedUser] = useState("")
  const [searchInput, setSearchInput] = useState("")
  const [search, setSearch] = useState("")
  const [statusFilter, setStatusFilter] = useState("")
  const [page, setPage] = useState(0)
  const [limit, setLimit] = useState(50)
  const filterId = useId()
  const [selected, setSelected] = useState("")
  const [grade, setGrade] = useState("")
  const [groupId, setGroupId] = useState("")
  const [transferId, setTransferId] = useState("")
  const [specialReason, setSpecialReason] = useState("")
  const valid = z.guid().safeParse(institutionId).success && !!session
  const invalidLinkedUser = !!linkedUser && !z.guid().safeParse(linkedUser).success
  const base = `/institutions/${institutionId}`

  const levels = useStudentSearchLevels(valid ? institutionId : undefined, session?.user.id)

  const students = useQuery({
    queryKey: ["students", institutionId, search, statusFilter, grade, page, limit, session?.user.id], enabled: valid,
    queryFn: ({ signal }) => api(`${base}/students?search=${encodeURIComponent(search)}${statusFilter ? `&status=${statusFilter}` : ""}${grade ? `&level_id=${encodeURIComponent(grade)}` : ""}&limit=${limit + 1}&offset=${page * limit}`, session!.user.id, z.array(studentSchema), { signal }),
  })
  const groups = useQuery({
    queryKey: ["student-groups", institutionId, session?.user.id], enabled: valid,
    queryFn: () => api(`${base}/academic/groups?limit=100`, session!.user.id, z.array(recordSchema)),
  })
  const enrollments = useQuery({
    queryKey: ["student-enrollments", institutionId, selected, session?.user.id], enabled: valid && !!selected,
    queryFn: () => api(`${base}/students/${selected}/enrollments`, session!.user.id, z.array(enrollmentSchema)),
  })

  const create = useMutation({
    mutationFn: () => api(`${base}/students`, session!.user.id, studentSchema, {
      method: "POST", body: JSON.stringify({ display_name: name.trim(), linked_user_id: linkedUser || null }),
    }),
    onSuccess: (row) => {
      setName(""); setLinkedUser(""); setSelected(row.id); setTransferId(""); setTab("enrollments")
      setCreateOpen(false)
      toast.success(t("created"))
      void queryClient.invalidateQueries({ queryKey: ["students", institutionId] })
    },
  })
  const enroll = useMutation({
    mutationFn: () => api(`${base}/students/${selected}/enrollments`, session!.user.id, enrollmentSchema, {
      method: "POST", body: JSON.stringify({ group_id: groupId, ...(specialReason.trim() ? { special_reason: specialReason.trim() } : {}) }),
    }),
    onSuccess: () => { toast.success(t("common:saved")); setGroupId(""); setSpecialReason(""); void queryClient.invalidateQueries({ queryKey: ["student-enrollments", institutionId, selected] }) },
  })
  const withdraw = useMutation({
    mutationFn: (id: string) => api(`${base}/enrollments/${id}/withdraw`, session!.user.id, enrollmentSchema, { method: "POST" }),
    onSuccess: () => {
      toast.success(t("common:saved"))
      void queryClient.invalidateQueries({ queryKey: ["student-enrollments", institutionId, selected] })
    },
  })

  const originEnrollment = enrollments.data?.find((item) => item.id === transferId)
  const originGroup = groups.data?.find((item) => item.id === originEnrollment?.group_id)
  const transferChoices = (groups.data ?? []).filter((item) =>
    originGroup && item.id !== originGroup.id && item.offering_id === originGroup.offering_id && item.status === "active"
  )
  if (!valid) return <p role="alert">{t("invalidScope")}</p>
  function submitStudent(event: FormEvent) {
    event.preventDefault()
    if (name.trim().length < 2 || invalidLinkedUser) return
    create.mutate()
  }
  function submitEnrollment(event: FormEvent) {
    event.preventDefault()
    if (selected && z.guid().safeParse(groupId).success) enroll.mutate()
  }

  return <div className="flex flex-col gap-6">
    <Link className="w-fit text-sm underline underline-offset-4" to={base}>{t("back")}</Link>
    <PageHeading title={t("studentSearch")} description={t("scopeHint")} action={
      <FormDialog open={createOpen} onOpenChange={setCreateOpen} title={t("createStudent")} trigger={t("createStudent")} pending={create.isPending}>
      <form onSubmit={submitStudent} className="grid gap-3 sm:grid-cols-2">
        <label className="flex flex-col gap-1 text-sm">{t("displayName")}<input className={inputClass} value={name} minLength={2} maxLength={200} required onChange={event => setName(event.target.value)} /></label>
        <label className="flex flex-col gap-1 text-sm">{t("linkedUser")}<input className={inputClass} value={linkedUser} onChange={event => setLinkedUser(event.target.value)} aria-invalid={invalidLinkedUser} aria-describedby="linked-user-hint" /></label>
        <p id="linked-user-hint" className="text-sm text-muted-foreground sm:col-span-2">{t("linkedUserHint")}</p>
        {invalidLinkedUser && <p role="alert" className="text-sm text-destructive sm:col-span-2">{t("invalidAccountId")}</p>}
        <PendingButton pending={create.isPending} pendingAction="saving" type="submit" className="w-fit" disabled={create.isPending || invalidLinkedUser}>{create.isPending ? t("saving") : t("create")}</PendingButton>
      </form>
        <ErrorNotice error={create.error} />
      </FormDialog>
    } />
    <Tabs value={tab} onValueChange={setTab} className="min-w-0 gap-4">
      <div className="max-w-full overflow-x-auto pb-1">
        <TabsList variant="line" aria-label={t("title")}>
          <TabsTrigger value="list">{t("studentList")}</TabsTrigger>
          {selected && <TabsTrigger value="enrollments">{t("enrollments")}</TabsTrigger>}
          {selected && <TabsTrigger value="record">{t("recordDetails")}</TabsTrigger>}
        </TabsList>
      </div>
      <TabsContent value="list">
    <FilterLayout>
      <FilterHeading title={t("studentList")} headingAs="h2" />
      <form onSubmit={event => { event.preventDefault(); setPage(0); setSearch(searchInput.trim()) }}>
        <FieldGroup className="grid items-end gap-3 rounded-lg border p-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto_auto]">
          <Field>
            <FieldLabel htmlFor={filterId + "-search"}>{t("searchByName")}</FieldLabel>
            <Input id={filterId + "-search"} type="search" maxLength={100} value={searchInput} onChange={event => setSearchInput(event.target.value)} />
          </Field>
          <Field>
            <FieldLabel htmlFor={filterId + "-grade"}>{t("filterGrade")}</FieldLabel>
            <NativeSelect id={filterId + "-grade"} className="w-full" value={grade} disabled={levels.isPending || levels.isError}
              onChange={event => { setGrade(event.target.value); setPage(0) }}>
              <NativeSelectOption value="">{t(levels.isPending ? "loading" : "allGrades")}</NativeSelectOption>
              {levels.data?.map(level => <NativeSelectOption key={level.id} value={level.id}>{level.name}</NativeSelectOption>)}
            </NativeSelect>
            <ErrorNotice error={levels.error} />
          </Field>
          <Field>
            <FieldLabel htmlFor={filterId + "-status"}>{t("filterStatus")}</FieldLabel>
            <NativeSelect id={filterId + "-status"} className="w-full" value={statusFilter} onChange={event => { setStatusFilter(event.target.value); setPage(0) }}>
              <NativeSelectOption value="">{t("allStatuses")}</NativeSelectOption>
              <NativeSelectOption value="active">{t("status_active")}</NativeSelectOption>
              <NativeSelectOption value="inactive">{t("status_inactive")}</NativeSelectOption>
              <NativeSelectOption value="transferred">{t("status_transferred")}</NativeSelectOption>
            </NativeSelect>
          </Field>
          <Button type="submit" variant="outline">{t("searchButton")}</Button>
        </FieldGroup>
      </form>
      <FilterPanel>
        <FilterResults filterKey={JSON.stringify([base, search, statusFilter, grade])} limit={limit} page={page + 1} loading={students.isFetching}>
          {students.isPending ? <p role="status" className="p-4">{t("loading")}</p> : students.isError ? <div className="p-4"><ErrorNotice error={students.error}/></div> : students.data?.length ? (
            <table aria-label={t("studentList")} className="w-full text-left text-sm">
                <thead className="sticky top-0 border-b bg-card text-muted-foreground">
                  <tr>
                    <th scope="col" className="px-3 py-2">{t("displayName")}</th>
                    <th scope="col" className="px-3 py-2">{t("studentStatus")}</th>
                    <th scope="col" className="px-3 py-2">{t("conduct.actions")}</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {students.data.slice(0, limit).map(row => (
                    <tr key={row.id} className="hover:bg-muted/40">
                      <th scope="row" className="px-3 py-3 font-medium">{row.display_name}</th>
                      <td className="px-3 py-3"><StatusBadge status={row.status}>{t(`status_${row.status}`, row.status)}</StatusBadge></td>
                      <td className="px-3 py-3">
                        <DropdownMenu modal={false}>
                          <DropdownMenuTrigger render={<Button size="icon" variant="ghost" />}
                            aria-label={t("studentActions", { name: row.display_name })}>
                            <HugeiconsIcon icon={MoreVerticalIcon} aria-hidden="true" />
                          </DropdownMenuTrigger>
                          <DropdownMenuContent align="end" className="w-max">
                            <DropdownMenuGroup>
                              <DropdownMenuItem onClick={() => { setSelected(row.id); setTransferId(""); setTab("record") }}>{t("conduct.viewProfile")}</DropdownMenuItem>
                              <DropdownMenuItem onClick={() => { setSelected(row.id); setTransferId(""); setTab("enrollments") }}>{t("viewEnrollments")}</DropdownMenuItem>
                              <DropdownMenuItem onClick={() => setCredential(row)}>{t("common:accountProfile.issue")}</DropdownMenuItem>
                              {row.status === "active" && <DropdownMenuItem onClick={() => setTicket(row)}>{t("conduct.create")}</DropdownMenuItem>}
                            </DropdownMenuGroup>
                          </DropdownMenuContent>
                        </DropdownMenu>
                      </td>
                    </tr>
                  ))}
                </tbody>
            </table>
          ) : <p role="status" className="p-4">{t("empty")}</p>}
        </FilterResults>
        <FilterPagination
          limit={limit}
          pageSizes={[10, 20, 50]}
          page={page + 1}
          loading={students.isFetching}
          onLimitChange={size => { setLimit(size); setPage(0) }}
          hasPrevious={page > 0}
          hasNext={(students.data?.length ?? 0) > limit}
          previous={() => setPage(value => Math.max(0, value - 1))}
          next={() => setPage(value => value + 1)}
        />
      </FilterPanel>
    </FilterLayout>
      </TabsContent>
      <TabsContent value="enrollments">
    {selected && <section className="rounded-lg border border-border bg-card p-5" aria-labelledby="enrollment-title">
      <h2 id="enrollment-title" className="mb-3 text-lg font-medium">{t("enrollments")}</h2>
      <form onSubmit={submitEnrollment} className="mb-4 flex flex-wrap items-end gap-2">
        <label className="min-w-0 flex-1 text-sm">{t("group")}<select className={inputClass} required value={groupId} onChange={event => setGroupId(event.target.value)}><option value="">{groups.isPending ? t("loading") : t("selectGroup")}</option>{groups.data?.filter(row => row.status === "active").map(row => <option key={row.id} value={row.id}>{String(row.code || row.id)}</option>)}</select></label>
        <label className="min-w-0 flex-1 text-sm">{t("specialEnrollmentReason")}<input className={inputClass} value={specialReason} maxLength={500} onChange={(event) => setSpecialReason(event.target.value)} /></label>
        <PendingButton pending={enroll.isPending} pendingAction="saving" type="submit" disabled={enroll.isPending || groups.isError || (specialReason.trim().length > 0 && specialReason.trim().length < 3)}>{t("enroll")}</PendingButton>
      </form>
      {groups.isError && <ErrorNotice error={groups.error}/>}<ErrorNotice error={enroll.error}/><ErrorNotice error={withdraw.error}/>
      {enrollments.isPending ? <p role="status">{t("loading")}</p> : enrollments.isError ? <ErrorNotice error={enrollments.error}/> : enrollments.data?.length ? <ul className="divide-y divide-border">{enrollments.data.map(row => <li key={row.id} className="flex flex-wrap items-center justify-between gap-2 py-3"><span>{String(groups.data?.find(group => group.id === row.group_id)?.code || row.group_id)} · {t(`status_${row.status}`, row.status)}</span>{row.status === "active" && <div className="flex flex-wrap gap-2">
        {row.manual_origin && <Button variant="outline" onClick={() => setTransferId((prior) => prior === row.id ? "" : row.id)}>{t("transferGroup")}</Button>}
        <PendingButton pending={withdraw.isPending} variant="outline" onClick={() => confirmation.ask(t("common:confirmWithdrawal"), () => withdraw.mutate(row.id), true)}>{t("withdraw")}</PendingButton>
      </div>}</li>)}</ul> : <p role="status">{t("emptyEnrollments")}</p>}
      {originEnrollment && <GroupTransfer key={originEnrollment.id} institution={institutionId!} record={selected}
        token={session!.user.id} enrollment={originEnrollment.id} choices={transferChoices} onDone={() => setTransferId("")} />}
    </section>}
      </TabsContent>
      <TabsContent value="record" className="grid gap-4">
    {selected && <GuardianPanel institutionId={institutionId!} recordId={selected} token={session!.user.id} editable={canEditRecords} />}
    {selected && canEditRecords && <StudentEditPanel institutionId={institutionId!} recordId={selected} token={session!.user.id} />}
    {selected && <SectionControls key={selected} institution={institutionId!} record={selected} token={session!.user.id} groups={groups.data} />}
    {selected && <HistoryPanel institutionId={institutionId!} recordId={selected} token={session!.user.id} />}
    {selected && <ConductHistory key={selected} scope={{ base, recordId: selected, userId: session!.user.id }} />}
      </TabsContent>
    </Tabs>
    {confirmation.dialog}
    {ticket && <ConductReportDialog key={ticket.id} scope={{ base, recordId: ticket.id, userId: session!.user.id }} name={ticket.display_name} close={() => setTicket(null)} />}
    {credential && <IssueCredentialDialog base={base} record={credential.id} name={credential.display_name} user={session!.user.id} close={() => setCredential(null)} />}
  </div>
}

function SectionControls(props: ComponentProps<typeof StudentSections>) {
  const { t } = useTranslation("students")
  const [open, setOpen] = useState(false)
  return <><Button type="button" variant="outline" className="w-fit" aria-expanded={open} onClick={() => setOpen((value) => !value)}>{t("sectionMemberships")}</Button>{open && <StudentSections {...props} />}</>
}
