import InstitutionMapPicker from "../institutional/InstitutionMapPicker"
import type { MapPoint } from "../institutional/institution-territory"
import { ArrowRight01Icon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"
import { CenterCard, centerSchema, TransferCenterPicker, type TransferCenter } from "./TransferCenterPicker"
import { TransferStudentPicker, type TransferStudent } from "./TransferStudentPicker"
import { PendingButton } from "../../components/PendingButton"
import { PageLoading } from "../../components/PageLoading"
import { StatusBadge } from "../../components/StatusBadge"
import { useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Link, useParams } from "react-router-dom"
import { z } from "zod"
import { Button } from "@workspace/ui/components/button"
import { Input } from "@workspace/ui/components/input"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { PageHeading, useActionConfirmation } from "../../components/WorkspaceUI"
import { useAuth } from "../auth/provider"
import { api, ApiError } from "../../services/http"
import { AcademicRecord, academicRecordSchema, StudentRequestError } from "./AcademicRecord"

const sectionSchema = z.object({ id: z.guid(), name: z.string(), period: z.string(), level: z.string() })
const transferSchema = z.object({
  id: z.guid(), student_name: z.string(), source: centerSchema, destination: centerSchema,
  section: sectionSchema.nullable(), status: z.string(), created_at: z.string(),
  expires_at: z.string(), decided_at: z.string().nullable(), decision_note: z.string().nullable(),
  expired: z.boolean(),
  completed_at: z.string().nullable(),
})
const reviewSchema = z.object({
  record: academicRecordSchema, guardian_name: z.string().nullable(),
  guardian_phone: z.string().nullable(), relationship_type: z.string(),
})
const guardianSchema = z.object({ id: z.guid(), name: z.string().nullable(), relationship_type: z.string() })

type Transfer = z.infer<typeof transferSchema>
type Scope = { institutionId: string; token: string }
const root = (id: string) => `/institutions/${id}`
const managerPath = (id: string) => `${root(id)}/student-transfers`
const guardianPath = (id: string) => `${root(id)}/guardians/me/transfers`

export function useTransferList({ institutionId, token }: Scope, guardian: boolean, page = 0, enabled = true) {
  const path = guardian ? guardianPath(institutionId) : managerPath(institutionId)
  return useQuery({
    queryKey: [path, token, "list", page],
    enabled,
    queryFn: ({ signal }) => api(`${path}?offset=${page * 50}`, token, z.array(transferSchema), { signal }),
  })
}

const transferValidationMessages = {
  record_id: "transferInvalidStudent",
  destination_id: "transferInvalidCenter",
  guardian_link_id: "transferInvalidGuardian",
  evidence_verified: "transferVerifyEvidence",
  evidence_ref: "transferInvalidEvidence",
  guardian_phone: "transferInvalidPhone",
} as const

const requestSchema = z.object({
  record_id: z.guid(),
  destination_id: z.guid(),
  guardian_link_id: z.guid(),
  evidence_verified: z.literal(true),
  evidence_ref: z.string().trim().min(5).max(1000),
  guardian_phone: z.string().regex(/^\+?[0-9 ()-]{7,30}$/).nullable(),
})

function transferValidationMessage(field: unknown) {
  return typeof field === "string" && Object.hasOwn(transferValidationMessages, field)
    ? transferValidationMessages[field as keyof typeof transferValidationMessages]
    : "transferInvalidRequest"
}

function NewTransfer({ institutionId, token }: Scope) {
  const { t } = useTranslation("students")
  const cache = useQueryClient()
  const [step, setStep] = useState("student")
  const [student, setStudent] = useState<TransferStudent | null>(null)
  const recordId = student?.id ?? ""
  const [center, setCenter] = useState<TransferCenter | null>(null)
  const [validationError, setValidationError] = useState("")
  const [guardianId, setGuardianId] = useState("")
  const path = managerPath(institutionId)
  const guardians = useQuery({
    queryKey: [path, token, "links", recordId], enabled: !!recordId,
    queryFn: ({ signal }) => api(`${path}/guardians/${recordId}`, token, z.array(guardianSchema), { signal }),
  })
  const submit = useMutation({
    mutationFn: (data: z.infer<typeof requestSchema>) => api(path, token, transferSchema, {
      method: "POST", body: JSON.stringify(data),
    }),
    onSuccess: async () => {
      setStudent(null)
      setGuardianId("")
      setCenter(null)
      setStep("student")
      await cache.invalidateQueries({ queryKey: [path, token, "list"] })
    },
  })
  function submitRequest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submit.isPending) return
    submit.reset()
    const fields = new FormData(event.currentTarget)
    const data = requestSchema.safeParse({
      record_id: recordId,
      destination_id: center?.id,
      guardian_link_id: guardianId,
      evidence_verified: fields.has("verified"),
      evidence_ref: fields.get("evidence") ?? "",
      guardian_phone: fields.get("phone")?.toString().trim() || null,
    })
    if (!data.success) {
      setValidationError(transferValidationMessage(data.error.issues[0]?.path[0]))
      return
    }
    setValidationError("")
    submit.mutate(data.data)
  }
  const submissionError = submit.error instanceof ApiError && submit.error.status === 422
    ? submit.error.detail === "Different destination required"
      ? "transferInvalidCenter"
      : transferValidationMessage(submit.error.validationFields[0])
    : null
  const formError = validationError || submissionError

  return <Tabs value={step} onValueChange={setStep}>
    <TabsList><TabsTrigger value="student">{t("transferStudentStep")}</TabsTrigger>
      <TabsTrigger value="destination" disabled={!student}>{t("transferDestinationStep")}</TabsTrigger></TabsList>
    <TabsContent value="student" className="grid gap-4">
      <div className="flex flex-wrap items-center gap-3">
        {student && <p role="status" className="font-semibold">{student.display_name}</p>}
        <TransferStudentPicker institutionId={institutionId} token={token} student={student}
          onConfirm={selected => {
            if (selected.id !== recordId) setGuardianId("")
            setStudent(selected)
          }} />
      </div>
      <Button type="button" className="w-fit" disabled={!student} onClick={() => setStep("destination")}>{t("transferNext")}</Button>
    </TabsContent>
    <TabsContent value="destination" className="grid gap-4">
      <p className="font-semibold">{student?.display_name}</p>
      <div className="grid justify-items-start gap-3">
        {center && <CenterCard center={center} />}
        <TransferCenterPicker path={path} token={token} center={center} onConfirm={setCenter} />
      </div>
      <form className="grid gap-4" onSubmit={submitRequest}>
        <label>{t("transferGuardian")}
          <NativeSelect required className="block" value={guardianId} onChange={event => setGuardianId(event.target.value)}>
            <NativeSelectOption value="">{t("transferSelectGuardian")}</NativeSelectOption>
            {guardians.data?.map(item => <NativeSelectOption key={item.id} value={item.id}>
              {[item.name, item.relationship_type].filter(Boolean).join(" · ")}
            </NativeSelectOption>)}
          </NativeSelect>
        </label>
        <label>{t("transferVerifiedPhone")}<Input name="phone" type="tel" minLength={7} maxLength={31} /></label>
        <label>{t("evidenceRef")}<Input name="evidence" required minLength={5} maxLength={1000} /></label>
        <label className="flex items-start gap-2"><input name="verified" required type="checkbox" />{t("transferVerifyEvidence")}</label>
        <PendingButton pending={submit.isPending} pendingAction="sending" type="submit" className="w-fit" disabled={!center || !guardianId || submit.isPending}>{t("transferSend")}</PendingButton>
      </form>
      <StudentRequestError error={guardians.error} />
      {formError && <p role="alert" className="text-sm text-destructive">
        {t(formError)}
      </p>}
      {!submissionError && <StudentRequestError error={submit.error} />}
    </TabsContent>
    {submit.isSuccess && <p role="status">{t("transferSent")}</p>}
  </Tabs>
}

function TransferSummary({ item, showDestinationLocation }: { item: Transfer; showDestinationLocation: boolean }) {
  const { t, i18n } = useTranslation("students")
  return <>
    <div className="flex flex-wrap items-baseline justify-between gap-2">
      <h3 className="font-semibold">{item.student_name}</h3>
      <StatusBadge status={item.status}>{t(`transferStatus_${item.status}`)}</StatusBadge>
    </div>
    <div className="relative">
      <dl className="grid gap-2 sm:grid-cols-2 sm:gap-10">
        <div className="min-w-0 rounded-lg border bg-muted/30 p-3">
          <dt className="mb-1 text-xs font-medium text-muted-foreground">{t("transferOriginLabel")}</dt>
          <dd className="break-words text-sm font-semibold">{item.source.name}</dd>
        </div>
        <div className="min-w-0 rounded-lg border bg-card p-3">
          <dt className="mb-1 text-xs font-medium text-muted-foreground">{t("transferDestinationLabel")}</dt>
          <dd className="break-words text-sm">
            {showDestinationLocation ? <CenterCard center={item.destination} />
              : <strong className="font-semibold">{item.destination.name}</strong>}
          </dd>
        </div>
      </dl>
      <HugeiconsIcon icon={ArrowRight01Icon} aria-hidden="true"
        className="absolute top-1/2 left-1/2 hidden size-4 -translate-x-1/2 -translate-y-1/2 text-muted-foreground sm:block" />
    </div>
    {item.section && item.decided_at && <div className="grid gap-1 rounded-md border bg-muted/30 p-3 text-sm">
      <strong>{t("transferReceipt")}</strong>
      <p className="break-all">{t("transferReference")} {item.id}</p>
      <p>{new Date(item.decided_at).toLocaleString(i18n.language, { timeZone: "America/Costa_Rica" })}</p>
      <p>{item.section.period} · {item.section.level} · {item.section.name}</p>
    </div>}
    {item.decision_note && <p className="text-sm">{item.decision_note}</p>}
  </>
}

function TransferReview({ item, institutionId, token }: Scope & { item: Transfer }) {
  const { t } = useTranslation("students")
  const cache = useQueryClient()
  const path = managerPath(institutionId)
  const [sectionId, setSectionId] = useState(item.section?.id ?? "")
  const review = useQuery({
    queryKey: [path, token, "review", item.id], gcTime: 0,
    queryFn: ({ signal }) => api(`${path}/${item.id}/review`, token, reviewSchema, { signal }),
  })
  const sections = useQuery({
    queryKey: [path, token, "sections"],
    queryFn: ({ signal }) => api(`${path}/sections`, token, z.array(sectionSchema), { signal }),
  })
  const decide = useMutation({
    mutationFn: ({ section_id, note }: { section_id: string | null; note: string }) =>
      api(`${path}/${item.id}/decision`, token, transferSchema, {
        method: "POST", body: JSON.stringify({ section_id, note }),
      }),
    onSuccess: () => cache.invalidateQueries({ queryKey: [path, token, "list"] }),
  })
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const action = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value")
    if (action !== "accept" && action !== "reject") return
    if (action === "accept" && !sectionId) return
    decide.mutate({ section_id: action === "accept" ? sectionId : null, note: String(new FormData(event.currentTarget).get("note")).trim() })
  }
  return <div className="grid gap-4">
    <StudentRequestError error={review.error || sections.error || decide.error} />
    {review.isPending && <p role="status">{t("loading")}</p>}
    {review.data && <>
      <AcademicRecord record={review.data.record} />
      <p>{t("transferGuardian")} · {review.data.guardian_name ?? review.data.relationship_type}</p>
      <p>{t("transferVerifiedPhone")} · {review.data.guardian_phone ?? t("recordEmpty")}</p>
      <form onSubmit={submit} className="grid gap-3">
        <NativeSelect aria-label={t("transferSection")} value={sectionId} onChange={event => setSectionId(event.target.value)}>
          <NativeSelectOption value="">{t("transferSelectSection")}</NativeSelectOption>
          {sections.data?.map(section => <NativeSelectOption key={section.id} value={section.id}>
            {section.period} · {section.level} · {section.name}
          </NativeSelectOption>)}
        </NativeSelect>
        <label>{t("transferDecisionNote")}<Input name="note" required minLength={3} maxLength={1500} /></label>
        <div className="flex flex-wrap gap-2">
          <PendingButton pending={decide.isPending && !!decide.variables?.section_id} pendingAction="sending" type="submit" value="accept" disabled={!sectionId || decide.isPending}>{t("transferAccept")}</PendingButton>
          <PendingButton pending={decide.isPending && !decide.variables?.section_id} pendingAction="sending" type="submit" value="reject" variant="outline" disabled={decide.isPending}>{t("transferReject")}</PendingButton>
        </div>
      </form>
    </>}
  </div>
}

export function TransferInbox({ institutionId, token, guardian = false }: Scope & { guardian?: boolean }) {
  const { t } = useTranslation("students")
  const cache = useQueryClient()
  const confirm = useActionConfirmation()
  const [reviewId, setReviewId] = useState("")
  const [page, setPage] = useState(0)
  const path = guardian ? guardianPath(institutionId) : managerPath(institutionId)
  const query = useTransferList({ institutionId, token }, guardian, page)
  const action = useMutation({
    mutationFn: (item: Transfer) => api(`${path}/${item.id}/${guardian ? "confirm" : "cancel"}`, token, transferSchema, {
      method: "POST", body: guardian ? JSON.stringify({ decided_at: item.decided_at }) : undefined,
    }),
    onSuccess: async () => {
      await Promise.all([
        cache.invalidateQueries({ queryKey: [path, token, "list"] }),
        ...(guardian ? [
          cache.invalidateQueries({ queryKey: ["my-context", token] }),
          cache.invalidateQueries({ queryKey: ["guardian-students"] }),
          cache.invalidateQueries({ queryKey: ["guardian-record"] }),
        ] : []),
      ])
    },
  })
  return <section className="grid gap-4">
    <h2 className="text-lg font-semibold">{t(guardian ? "transferUpdates" : "transferRequests")}</h2>
    {query.isPending && (guardian ? <PageLoading /> : <p role="status">{t("loading")}</p>)}
    {!query.data?.length && query.isSuccess && <p>{t("transferEmpty")}</p>}
    <StudentRequestError error={query.error || action.error} />
    {guardian && action.isSuccess && <p role="status">{t("transferStatus_completed")}</p>}
    {query.data?.map(item => {
      const awaiting = item.status === "awaiting_guardian_confirmation"
      const open = awaiting || item.status === "requested"
      const unexpired = !item.expired
      return <article key={item.id} className="grid gap-3 rounded-lg border bg-card p-4">
        <TransferSummary item={item} showDestinationLocation={guardian} />
        {guardian && item.status === "completed" && <Link className="w-fit text-sm text-primary underline"
          to={`${root(item.destination.id)}/guardians`}>{t("myLinkedStudents")} · {item.destination.name}</Link>}
        {guardian && awaiting && unexpired && <>
          <p className="text-sm text-muted-foreground">{t("transferAwaitingFamily")}</p>
          <PendingButton pending={action.isPending && action.variables?.id === item.id} pendingAction="confirmingTransfer" disabled={action.isPending} type="button" className="w-fit"
            onClick={() => confirm.ask(t("transferConfirmMessage"), () => action.mutate(item), "success")}>{t("transferAcceptAndConfirm")}</PendingButton>
        </>}
        {!guardian && open && item.source.id === institutionId && <PendingButton pending={action.isPending && action.variables?.id === item.id} disabled={action.isPending} type="button" variant="outline" className="w-fit"
          onClick={() => confirm.ask(t("transferCancelMessage"), () => action.mutate(item), true)}>{t("transferCancel")}</PendingButton>}
        {!guardian && open && unexpired && item.destination.id === institutionId && <>
          <Button type="button" variant="outline" className="w-fit" aria-expanded={reviewId === item.id}
            onClick={() => setReviewId(reviewId === item.id ? "" : item.id)}>{t("transferReview")}</Button>
          {reviewId === item.id && <TransferReview key={item.decided_at ?? item.id} item={item} institutionId={institutionId} token={token} />}
        </>}
        {open && !unexpired && <p className="text-sm">{t("transferExpired")}</p>}
      </article>
    })}
    {(page > 0 || query.data?.length === 50) && <nav className="flex gap-2" aria-label={t("transferRequests")}>
      <Button type="button" variant="outline" disabled={page === 0} onClick={() => setPage(page - 1)}>{t("transferPrevious")}</Button>
      <Button type="button" variant="outline" disabled={query.data?.length !== 50} onClick={() => setPage(page + 1)}>{t("transferNext")}</Button>
    </nav>}
    {confirm.dialog}
  </section>
}

function CenterLocationEditor({ center, institutionId, token }: Scope & { center: TransferCenter }) {
  const { t } = useTranslation(["students", "common"])
  const [point, setPoint] = useState<MapPoint | null>(() => {
    const coordinates = center.map_coordinates?.split(",").map(Number)
    if (!coordinates || coordinates.length !== 2) return null
    const [latitude, longitude] = coordinates
    return latitude !== undefined && longitude !== undefined &&
      Math.abs(latitude) <= 90 && Math.abs(longitude) <= 180 ? [latitude, longitude] : null
  })
  const cache = useQueryClient()
  const path = managerPath(institutionId)
  const location = useMutation({
    mutationFn: ([latitude, longitude]: MapPoint) => api(`${path}/location`, token, centerSchema, {
      method: "PUT", body: JSON.stringify({ latitude, longitude }),
    }),
    onSuccess: saved => cache.setQueryData([path, token, "location"], saved),
  })
  return <form className="mt-3 grid gap-3" onSubmit={event => {
    event.preventDefault()
    if (point && !location.isPending) location.mutate(point)
  }}>
    <p className="text-sm text-muted-foreground">{t("common:institutionLocation.pickPoint")}</p>
    <InstitutionMapPicker point={point} onPick={setPoint} territory="" focus={null} />
    {point && <p className="text-sm tabular-nums">{point.map(value => value.toFixed(6)).join(", ")}</p>}
    <PendingButton pending={location.isPending} pendingAction="saving" disabled={!point} type="submit" className="w-fit">
      {t("transferSaveLocation")}
    </PendingButton>
    <StudentRequestError error={location.error} />
    {location.data && <CenterCard center={location.data} />}
  </form>
}

function CenterLocation({ institutionId, token }: Scope) {
  const { t } = useTranslation("students")
  const [open, setOpen] = useState(false)
  const path = managerPath(institutionId)
  const center = useQuery({
    queryKey: [path, token, "location"],
    queryFn: ({ signal }) => api(`${path}/location`, token, centerSchema, { signal }),
    enabled: open,
  })
  return <details className="rounded-lg border bg-card p-4" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary className="cursor-pointer font-semibold">{t("transferCenterLocation")}</summary>
    {open && (center.data ? <CenterLocationEditor center={center.data} institutionId={institutionId} token={token} />
      : center.isPending ? <p role="status">{t("loading")}</p> : <StudentRequestError error={center.error} />)}
  </details>
}

export function InstitutionTransfersPage() {
  const { institutionId = "" } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("students")
  const token = session?.user.id ?? ""
  const scope = { institutionId, token }
  const access = useQuery({
    queryKey: [managerPath(institutionId), token, "access"], enabled: !!token && z.guid().safeParse(institutionId).success,
    queryFn: ({ signal }) => api(`${managerPath(institutionId)}/destinations`, token, z.array(centerSchema), { signal }),
    retry: false,
  })
  return <div className="grid gap-6">
    <PageHeading title={t("transfers")} action={<Link className="text-primary underline" to={`${root(institutionId)}/students/search`}>{t("studentSearch")}</Link>} />
    {access.isPending && <p role="status">{t("loading")}</p>}
    <StudentRequestError error={access.error} />
    {access.isSuccess && <>
      <Tabs defaultValue="inbox">
        <TabsList><TabsTrigger value="inbox">{t("transferRequests")}</TabsTrigger><TabsTrigger value="new">{t("transferNew")}</TabsTrigger></TabsList>
        <TabsContent value="inbox"><TransferInbox {...scope} /></TabsContent>
        <TabsContent value="new"><NewTransfer {...scope} /></TabsContent>
      </Tabs>
      <CenterLocation {...scope} />
    </>}
  </div>
}
