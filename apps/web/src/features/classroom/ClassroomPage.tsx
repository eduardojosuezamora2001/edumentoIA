import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
import { Badge } from "@workspace/ui/components/badge"
import { PendingButton } from "../../components/PendingButton"
import { HugeiconsIcon } from "@hugeicons/react"
import { BookOpen01Icon, CheckmarkCircle02Icon, Settings01Icon } from "@hugeicons/core-free-icons"
import { ConductReportDialog } from "../students/ConductReports"
import { FilterHeading, FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { Field, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { toast } from "sonner"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs"
import { PageHeading, useActionConfirmation } from "../../components/WorkspaceUI"
import { useId, useState, type FormEvent } from "react"
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button, buttonVariants } from "@workspace/ui/components/button"
import { z } from "zod"
import { useAuth } from "../auth/provider"
import { GroupReferences } from "../curriculum/GroupReferences"
import { QuestionGenerator } from "./QuestionGenerator"
import { api, ApiError } from "../../services/http"
import {
  accessSchema,
  activitySchema,
  attemptSchema,
  control,
  panel,
  pathFor,
  questionSchema,
  send,
  type Activity,
  type Question,
} from "../../services/classroom"
import { ActivityEditor } from "./ActivityEditor"
import { QuestionEditor } from "./QuestionEditor"
import { Submissions } from "./Submissions"
import { Attachments } from "./Attachments"
import { Preview } from "./Preview"
import { ExamPdfDialog } from "./ExamPdfDialog"
import { StudentCourse, StudentCourseHeading } from "./StudentCourse"
import { PublishedActivitySettings } from "./PublishedActivitySettings"

function WorkForm({
  institution,
  token,
  activity,
  teacher,
  storageAvailable,
}: {
  institution: string
  token: string
  activity: Activity
  teacher: boolean
  storageAvailable: boolean
}) {
  const { t } = useTranslation("classroom")
  const confirmation = useActionConfirmation()
  const [attachments, setAttachments] = useState<string[]>([])
  const submit = useMutation({
    mutationFn: (body: unknown) =>
      send(
        `${pathFor(institution)}/activities/${activity.id}/submissions`,
        token,
        z.object({ status: z.string() }),
        body
      ),
  })
  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const payload = {
      mode: teacher ? "in_person" : "digital",
      text: String(data.get("text") ?? ""),
      attachments,
      teammates: String(data.get("students") ?? "")
        .split(",")
        .map((value) => value.trim())
        .filter(Boolean),
    }
    if (teacher) submit.mutate(payload)
    else confirmation.ask(t("confirmSubmitWork"), () => submit.mutate(payload))
  }
  return (
    <form onSubmit={save} className="flex flex-col gap-3">
      <label>
        {t(teacher ? "inPerson" : "submission")}
        <textarea
          className={control}
          name="text"
          maxLength={30000}
          required={!teacher}
        />
      </label>
      {teacher && (
        <label>
          {t("studentIds")}
          <input className={control} name="students" required />
        </label>
      )}
      {!teacher && (
        <Attachments
          institution={institution}
          activity={activity.id}
          token={token}
          upload={storageAvailable}
          selected={attachments}
          onSelect={setAttachments}
        />
      )}
      <PendingButton pending={submit.isPending} type="submit">
        {t("submitWork")}
      </PendingButton>
      {submit.isError && <p role="alert">{t("requestError")}</p>}
      {submit.isSuccess && <p role="status">{t("saved")}</p>}
      {confirmation.dialog}
    </form>
  )
}

function ResultsList({
  institution,
  token,
  activity,
  group,
  teacher,
}: {
  institution: string
  token: string
  activity: Activity
  group: string
  teacher: boolean
}) {
  const { t } = useTranslation("classroom")
  const [expanded, setExpanded] = useState(false)
  const rows = useQuery({
    queryKey: ["activity-attempts", institution, activity.id, token],
    enabled: expanded,
    queryFn: ({ signal }) =>
      api(
        `${pathFor(institution)}/activities/${activity.id}/attempts`,
        token,
        z.array(
          z.object({
            id: z.guid(),
            student_id: z.guid(),
            number: z.number(),
            status: z.string(),
          })
        ), { signal }
      ),
  })
  return (
    <Dialog open={expanded} onOpenChange={setExpanded}>
      <DialogTrigger render={<Button type="button" variant="outline" className="w-fit" />}>
        {t("results")}
      </DialogTrigger>
      <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{t("results")}</DialogTitle>
          <DialogDescription>{activity.content.title}</DialogDescription>
        </DialogHeader>
        {rows.isPending ? (
          <p role="status">{t("loading")}</p>
        ) : rows.isError ? (
          <p role="alert">{t("requestError")}</p>
        ) : rows.data.length === 0 ? (
          <p>{t("emptyAttempts")}</p>
        ) : (
          <ul className="grid gap-2">
            {rows.data.map((row) => (
              <li key={row.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-muted/30 p-3">
                <div className="grid min-w-0 gap-1">
                  <p className="font-medium">{t("attempt")} {row.number}</p>
                  {teacher ? <p className="wrap-anywhere text-xs text-muted-foreground">{row.student_id}</p> : null}
                  <p className="text-sm text-muted-foreground">{t(row.status)}</p>
                </div>
                <Link
                  className={buttonVariants({ variant: "outline", size: "sm" })}
                  to={`/institutions/${institution}/classrooms/${group}/attempts/${row.id}`}
                >
                  {t(row.status === "in_progress" && !teacher ? "startResume" : "viewAttempt")}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </DialogContent>
    </Dialog>
  )
}

function StudentGradeDialog({ activity, grade }: {
  activity: Activity
  grade: NonNullable<Activity["student_result"]>
}) {
  const { t, i18n } = useTranslation("classroom")
  const number = new Intl.NumberFormat(i18n.language, { maximumFractionDigits: 2 })
  const percent = new Intl.NumberFormat(i18n.language, { style: "percent", maximumFractionDigits: 2 })
  const earned = Number(grade.earned_points)
  const total = Number(grade.total_points)
  return <Dialog>
    <DialogTrigger render={<Button type="button" variant="success" className="w-fit" />}>
      <HugeiconsIcon icon={CheckmarkCircle02Icon} data-icon="inline-start" aria-hidden="true" />
      {t("viewGrade")}
    </DialogTrigger>
    <DialogContent className="sm:max-w-md">
      <DialogHeader>
        <DialogTitle>{t("assessmentGrade")}</DialogTitle>
        <DialogDescription>{activity.content.title} · {t("attempt")} {grade.number}</DialogDescription>
      </DialogHeader>
      <dl className="grid gap-4 rounded-lg border bg-muted/30 p-4 sm:grid-cols-2">
        <div>
          <dt className="text-sm text-muted-foreground">{t("pointsEarned")}</dt>
          <dd className="text-2xl font-semibold tabular-nums">{number.format(earned)} / {number.format(total)}</dd>
        </div>
        {total > 0 ? <div>
          <dt className="text-sm text-muted-foreground">{t("gradePercentage")}</dt>
          <dd className="text-2xl font-semibold tabular-nums">{percent.format(earned / total)}</dd>
        </div> : null}
      </dl>
    </DialogContent>
  </Dialog>
}

export function ClassroomPage() {
  const { institutionId = "", groupId = "" } = useParams()
  const { session } = useAuth()
  const { t } = useTranslation("classroom")
  const token = session?.user.id ?? ""
  const cache = useQueryClient()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const valid =
    z.guid().safeParse(institutionId).success &&
    z.guid().safeParse(groupId).success &&
    !!token
  const base = pathFor(institutionId)
  const access = useQuery({
    queryKey: ["classroom-access", institutionId, groupId, session?.user.id],
    enabled: valid,
    queryFn: () =>
      api(`${base}/classrooms/${groupId}/access`, token, accessSchema),
  })
  const teacher = access.data?.teacher ?? false
  const linkedId = z.guid().safeParse(params.get("activity"))
  const linkedActivity = useQuery({
    queryKey: ["classroom", institutionId, groupId, "activity", linkedId.data, token],
    enabled: teacher && linkedId.success,
    queryFn: ({ signal }) => api(`${base}/activities/${linkedId.data}`, token, activitySchema, { signal }),
  })
  const [activityPage, setActivityPage] = useState(0)
  const [activityLimit, setActivityLimit] = useState(20)
  const [questionPage, setQuestionPage] = useState(0)
  const [tab, setTab] = useState("activities")
  const activities = useQuery({
    queryKey: ["classroom", institutionId, groupId, activityPage, activityLimit, token],
    enabled: access.isSuccess && tab === "activities",
    queryFn: ({ signal }) =>
      api(
        `${base}/classrooms/${groupId}/activities?limit=${activityLimit + 1}&offset=${activityPage * activityLimit}`,
        token,
        z.array(activitySchema), { signal }
      ),
  })
  const questions = useQuery({
    queryKey: ["questions", institutionId, groupId, questionPage],
    enabled: teacher && tab === "questions",
    queryFn: ({ signal }) =>
      api(
        `${base}/classrooms/${groupId}/questions?limit=20&offset=${questionPage * 20}`,
        token,
        z.array(questionSchema), { signal }
      ),
  })
  const confirmation = useActionConfirmation()
  const [localActivityEdit, setActivityEdit] = useState<
    Activity | null | undefined
  >()
  const activityEdit = localActivityEdit === undefined && linkedActivity.data?.group_id === groupId
    ? linkedActivity.data : localActivityEdit
  const [activityMode, setActivityMode] = useState<"settings" | "questions" | undefined>(
    () => linkedId.success && params.get("mode") === "settings" ? "settings" : undefined,
  )
  const [questionEdit, setQuestionEdit] = useState<
    Question | null | undefined
  >()
  const publish = useMutation({
    mutationFn: (id: string) =>
      send(`${base}/activities/${id}/publish`, token, activitySchema),
    onSuccess: (activity) => {
      setActivityEdit((current) => current?.id === activity.id ? activity : current)
      toast.success(t("common:saved"))
      return cache.invalidateQueries({
        queryKey: ["classroom", institutionId, groupId],
      })
    },
  })
  const start = useMutation({
    mutationFn: (id: string) =>
      send(`${base}/activities/${id}/attempts`, token, attemptSchema),
    onSuccess: (result) =>
      navigate(
        `/institutions/${institutionId}/classrooms/${groupId}/attempts/${result.id}`
      ),
  })
  if (!valid) return <p role="alert">{t("invalidRoute")}</p>
  if (access.isPending) return <p role="status">{t("loading")}</p>
  if (access.isLoadingError) return <p role="alert">{t("forbidden")}</p>
  const renderActivity = (activity: Activity) => {
    const attempt = activity.student_attempt
    const submitted = !!attempt && ["submitted", "graded", "released"].includes(attempt.status)
    const canStart = !submitted || attempt.number < activity.content.max_attempts
    return (
      <article key={activity.id} className={teacher ? panel : "grid gap-4 rounded-xl border bg-card p-4 sm:p-5"}>
        <div className="flex flex-wrap justify-between gap-2">
          <h2 className="text-lg font-medium">
            {activity.content.title}
          </h2>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm text-muted-foreground">{t(activity.content.kind)} · {t(activity.status)}</span>
            {submitted ? <Badge variant="outline" className="border-success/35 bg-success/10 text-success">
              <HugeiconsIcon icon={CheckmarkCircle02Icon} aria-hidden="true" data-icon="inline-start" />
              {t("assessmentSent")}
            </Badge> : null}
          </div>
        </div>
        {activity.content.description ? <p className="whitespace-pre-wrap">{activity.content.description}</p> : null}
        {teacher && activity.content.kind === "exam" && (
          <div><ExamPdfDialog institution={institutionId} activity={activity} token={token} /></div>
        )}
        {!teacher && activity.content.kind === "material" && (
          <Attachments
            institution={institutionId}
            activity={activity.id}
            token={token}
            upload={false}
          />
        )}
        <p className="whitespace-pre-wrap">
          {activity.content.instructions}
        </p>
        <p className="text-sm">
          {t("closes")}:{" "}
          <time dateTime={activity.content.closes_at}>
            {new Date(activity.content.closes_at).toLocaleString()}
          </time>{" "}
          · {t("points")}: {activity.content.points}
        </p>
        {activity.content.resources
          .filter((resource) => /^https:\/\//i.test(resource))
          .map((resource) => (
            <a
              key={resource}
              href={resource}
              target="_blank"
              rel="noopener noreferrer"
              className="break-all underline"
            >
              {resource}
            </a>
          ))}
        <div className="flex flex-wrap items-center gap-3">
          {teacher && (
            <Preview group={groupId}
              institution={institutionId}
              activity={activity.id}
              token={token}
            />
          )}
          {!!activity.content.rubric && (
            <Dialog>
              <DialogTrigger render={<Button type="button" variant="outline" />}>
                {t("viewRubric")}
              </DialogTrigger>
              <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-xl">
                <DialogHeader><DialogTitle>{t("rubric")}</DialogTitle></DialogHeader>
                <p className="whitespace-pre-wrap wrap-break-word text-sm">{activity.content.rubric}</p>
              </DialogContent>
            </Dialog>
          )}
          {teacher && activity.status !== "draft" ? <PublishedActivitySettings activity={activity} /> : null}
          {teacher && activity.status === "draft" && <>
            <Button
              variant="outline"
              onClick={() => setActivityMode("settings")}
            >
              <HugeiconsIcon icon={Settings01Icon} data-icon="inline-start" aria-hidden="true" />
              {t("activityConfiguration")}
            </Button>
            {["practice", "quiz", "exam"].includes(activity.content.kind) && (
              <Button variant="outline" onClick={() => setActivityMode("questions")}>
                <HugeiconsIcon icon={BookOpen01Icon} data-icon="inline-start" aria-hidden="true" />
                {t("viewActivityQuestions")}
              </Button>
            )}
            <PendingButton pending={publish.isPending} pendingAction="publishing"

              onClick={() => {
                confirmation.ask(t("confirmPublish"), () => publish.mutate(activity.id))
              }}
            >
              {t("publish")}
            </PendingButton>
          </>}
        </div>
        {teacher && (
          <Attachments
            institution={institutionId}
            activity={activity.id}
            token={token}
            upload={
              !!access.data?.storage_available &&
              activity.status === "draft"
            }
          />
        )}
        {activity.status === "published" &&
          ["exam", "quiz", "practice"].includes(
            activity.content.kind
          ) &&
          !teacher && canStart && (
            <PendingButton className="w-fit" pending={start.isPending && start.variables === activity.id}
              disabled={start.isPending}

              onClick={() => start.mutate(activity.id)}
            >
              {t(submitted ? "startAnotherAttempt" : "startResume")}
            </PendingButton>
          )}
        {!teacher && start.isError && start.variables === activity.id && (
          <p role="alert" className="text-sm text-destructive">
            {start.error instanceof ApiError && start.error.status === 409
              ? t(start.error.detail === "Outside assessment window" ? "assessmentOutsideWindow" : "assessmentUnavailable")
              : t("requestError")}
          </p>
        )}
        {activity.status === "published" &&
          ["assignment", "project"].includes(
            activity.content.kind
          ) && (
            <>
              <WorkForm
                institution={institutionId}
                token={token}
                activity={activity}
                teacher={teacher}
                storageAvailable={!!access.data?.storage_available}
              />
              <Submissions
                institution={institutionId}
                activity={activity.id}
                token={token}
                teacher={teacher}
              />
            </>
          )}
          {!teacher && activity.student_result ? <StudentGradeDialog activity={activity} grade={activity.student_result} /> : null}
          {activity.status !== "draft" &&
          ["exam", "quiz", "practice"].includes(
            activity.content.kind
          ) && (teacher ? (
            <Link className={buttonVariants({ variant: "outline", className: "w-fit" })}
              to={`${base}/classrooms/${groupId}/activities/${activity.id}/results`}>
              {t("results")}
            </Link>
          ) : (
            <ResultsList
              institution={institutionId}
              token={token}
              activity={activity}
              group={groupId}
              teacher={teacher}
            />
          ))}
      </article>
    )
  }
  return (
    <>
      {teacher ? <PageHeading title={[access.data.subject_name, access.data.code].filter(Boolean).join(" · ") || t("classroom")} /> : <StudentCourseHeading name={access.data.subject_name || t("classroom")} code={access.data.code} />}
      {teacher && <nav className="flex flex-wrap gap-2" aria-label={t("sections")}>
          <Link className="inline-flex min-h-10 items-center rounded-md border bg-card px-3 text-sm font-medium hover:bg-muted" to={`/institutions/${institutionId}/classrooms/${groupId}/attendance`}>{t("attendanceLink")}</Link>
          <Link className="inline-flex min-h-10 items-center rounded-md border bg-card px-3 text-sm font-medium hover:bg-muted" to={`/institutions/${institutionId}/classrooms/${groupId}/grades`}>{t("gradebookLink")}</Link>
          <Link className="inline-flex min-h-10 items-center rounded-md border bg-card px-3 text-sm font-medium hover:bg-muted" to={`/institutions/${institutionId}/classrooms/${groupId}/insights`}>{t("insights:section_monitor")}</Link>
      </nav>}
      <Tabs value={tab} onValueChange={(value) => {
        setTab(value)
        setActivityPage(0)
        setQuestionPage(0)
      }} className="min-w-0 gap-4">
        {teacher && activityEdit === undefined && <div className="max-w-full overflow-x-auto pb-2">
          <TabsList variant="line" aria-label={t("sections")}>
            {["activities", "students", "questions", "references", "ai"].map(item => (
              <TabsTrigger key={item} value={item}>{item === "references" ? t("curriculum:mepPlanning") : t(item)}</TabsTrigger>
            ))}
          </TabsList>
        </div>}
        <TabsContent value={tab} className="grid min-w-0 gap-4">
      {tab === "students" && teacher ? (
        <ClassroomStudents key={base + "/" + groupId + "/" + token} base={base} groupId={groupId} token={token} />
      ) : tab === "references" && teacher ? (
        <GroupReferences officialOnly key={groupId} institution={institutionId} group={groupId} token={token} />
      ) : tab === "ai" && teacher ? (
        <QuestionGenerator
          institution={institutionId}
          group={groupId}
          token={token}
          available={access.data?.ai_available ?? false}
          onActivitySaved={() => {
            toast.success(t("common:saved"))
            navigate(`/teacher-library?institution=${institutionId}`)
          }}
        />
      ) : tab === "questions" && teacher ? (
        <>
          <div className="flex justify-between gap-3">
            <h2 className="text-lg font-medium">{t("questions")}</h2>
            <Button onClick={() => setQuestionEdit(null)}>
              {t("newQuestion")}
            </Button>
          </div>
          {questions.isPending ? (
            <p role="status">{t("loading")}</p>
          ) : questions.isError ? (
            <p role="alert">{t("requestError")}</p>
          ) : !questions.data?.length ? (
            <p>{t("emptyQuestions")}</p>
          ) : (
            <ul className="divide-y divide-border">
              {questions.data.map((question) => (
                <li
                  key={question.id}
                  className="flex flex-wrap items-center justify-between gap-3 py-4"
                >
                  <div>
                    <p>{question.content.prompt}</p>
                    <p className="text-sm text-muted-foreground">
                      {t(question.content.kind)} · v{question.version} ·{" "}
                      {t(question.content.state)}
                    </p>
                  </div>
                  <Button
                    variant="outline"
                    onClick={() => setQuestionEdit(question)}
                  >
                    {t("newVersion")}
                  </Button>
                </li>
              ))}
            </ul>
          )}
          {questionEdit !== undefined && (
            <QuestionEditor
              key={questionEdit?.id ?? "new"}
              institution={institutionId}
              group={groupId}
              token={token}
              edit={questionEdit}
              onDone={() => setQuestionEdit(undefined)}
            />
          )}
        </>
      ) : (
        <>
          {teacher && activityEdit !== undefined && (
            <Button variant="outline" className="w-fit" onClick={() => {
              setActivityEdit(undefined)
              setActivityMode(undefined)
              if (params.has("activity")) {
                const next = new URLSearchParams(params)
                next.delete("activity")
                next.delete("mode")
                setParams(next, { replace: true })
              }
            }}>{t("activities")}</Button>
          )}
          {teacher && linkedId.success && linkedActivity.isError && <p role="alert">{t("requestError")}</p>}
          {activityEdit !== undefined && teacher && (activityEdit === null || activityMode) && (
            <ActivityEditor
              key={activityEdit ? activityEdit.id + ":" + activityEdit.revision + ":" + activityMode : "new"}
              mode={activityMode}
              institution={institutionId}
              group={groupId}
              token={token}
              edit={activityEdit}
              subjectId={access.data?.subject_id}
              questions={questions.data ?? []}
              onDone={() => activityEdit ? setActivityMode(undefined) : setActivityEdit(undefined)}
              onSaved={(activity) => {
                setActivityEdit(activity)
                setActivityMode(!activityEdit && ["practice", "quiz", "exam"].includes(activity.content.kind) ? "questions" : undefined)
              }}
            />
          )}
          {!teacher ? (
            <StudentCourse
              key={groupId}
              endpoint={`${base}/classrooms/${groupId}/sessions`}
              token={token}
              activities={(activities.data ?? []).slice(0, activityLimit)}
              pending={activities.isPending}
              error={activities.isError}
              renderActivity={renderActivity}
              pagination={activityPage > 0 || (activities.data?.length ?? 0) > activityLimit ? (
                <FilterPagination limit={activityLimit} page={activityPage + 1}
                  pageSizes={[10, 20, 50]} loading={activities.isFetching}
                  onLimitChange={limit => { setActivityLimit(limit); setActivityPage(0) }}
                  hasPrevious={activityPage > 0}
                  hasNext={(activities.data?.length ?? 0) > activityLimit}
                  previous={() => setActivityPage(page => page - 1)}
                  next={() => setActivityPage(page => page + 1)}
                />
              ) : null}
            />
          ) : activityEdit === undefined ? (
            <FilterLayout>
              <FilterHeading title={t("activities")} headingAs="h2">
                <div className="flex flex-wrap gap-2">
                  <Link className={buttonVariants({ variant: "outline" })}
                    to={`/teacher-library?institution=${institutionId}`}>{t("teacherActivities")}</Link>
                  <Button onClick={() => setActivityEdit(null)}>{t("newActivity")}</Button>
                </div>
              </FilterHeading>
              <FilterPanel>
                <FilterResults filterKey={groupId} limit={activityLimit} page={activityPage + 1} loading={activities.isFetching}>
                  {activities.isPending ? (
                    <p role="status" className="p-4">{t("loading")}</p>
                  ) : activities.isError ? (
                    <p role="alert" className="p-4">{t("requestError")}</p>
                  ) : activities.data.length ? (
                    <ul className="divide-y divide-border">
                      {activities.data.slice(0, activityLimit).map((activity) => (
                        <li key={activity.id}>
                          <Button
                            variant="ghost"
                            className="h-auto w-full flex-wrap justify-between whitespace-normal px-4 py-3 text-left"
                            onClick={() => setActivityEdit(activity)}
                          >
                            <span>{activity.content.title}</span>
                            <span className="text-muted-foreground">
                              {t(activity.content.kind)} · {t(activity.status)}
                            </span>
                          </Button>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="p-4">{t("emptyActivities")}</p>
                  )}
                </FilterResults>
                <FilterPagination
                  limit={activityLimit}
                  pageSizes={[10, 20, 50]}
                  page={activityPage + 1}
                  loading={activities.isFetching}
                  onLimitChange={(limit) => {
                setActivityLimit(limit)
                setActivityPage(0)
              }}
                  hasPrevious={activityPage > 0}
                  hasNext={(activities.data?.length ?? 0) > activityLimit}
                  previous={() => setActivityPage((page) => page - 1)}
                  next={() => setActivityPage((page) => page + 1)}
                />
              </FilterPanel>
            </FilterLayout>
          ) : activityEdit === null || activityMode ? null : activities.isPending && !activityEdit ? (
            <p role="status">{t("loading")}</p>
          ) : activities.isError && !activityEdit ? (
            <p role="alert">{t("requestError")}</p>
          ) : !activityEdit && !activities.data?.length ? (
            <p>{t("emptyActivities")}</p>
          ) : (
            <div className="flex flex-col gap-5">
              {(activityEdit ? [activityEdit] : activities.data ?? []).slice(0, activityLimit).map(renderActivity)}
            </div>
          )}
          {publish.isError && (
            <p role="alert">{t("requestError")}</p>
          )}
        </>
      )}
      {teacher && tab === "questions" && (
        <nav
          aria-label={t("pagination")}
          className="flex flex-wrap items-center gap-3"
        >
          <Button
            variant="outline"
            disabled={
              (tab === "questions" ? questionPage : activityPage) === 0 ||
              (tab === "questions"
                ? questions.isFetching
                : activities.isFetching)
            }
            onClick={() =>
              tab === "questions"
                ? setQuestionPage((page) => page - 1)
                : setActivityPage((page) => page - 1)
            }
          >
            {t("previous")}
          </Button>
          <span>
            {t("listPage", {
              count: (tab === "questions" ? questionPage : activityPage) + 1,
            })}
          </span>
          <Button
            variant="outline"
            disabled={
              (tab === "questions"
                ? questions.data?.length !== 20
                : (activities.data?.length ?? 0) <= activityLimit) ||
              (tab === "questions"
                ? questions.isFetching
                : activities.isFetching)
            }
            onClick={() =>
              tab === "questions"
                ? setQuestionPage((page) => page + 1)
                : setActivityPage((page) => page + 1)
            }
          >
            {t("next")}
          </Button>
        </nav>
      )}
        </TabsContent>
      </Tabs>
      {confirmation.dialog}
    </>
  )
}


function ClassroomStudents({ base, groupId, token }: { base: string; groupId: string; token: string }) {
  const { t } = useTranslation("classroom")
  const searchId = useId()
  const [search, setSearch] = useState("")
  const [limit, setLimit] = useState(20)
  const [requestedPage, setPage] = useState(1)
  const [conductStudent, setConductStudent] = useState<{ record_id: string; display_name: string } | null>(null)
  const roster = useQuery({
    queryKey: ["classroom-roster", base, groupId, token],
    queryFn: ({ signal }) => api(
      base + "/groups/" + groupId + "/roster", token,
      z.array(z.object({ enrollment_id: z.guid(), record_id: z.guid(), display_name: z.string() })),
      { signal },
    ),
  })
  const normalize = (value: string) => value.normalize("NFD").replace(/\p{M}/gu, "").toLocaleLowerCase()
  const term = normalize(search.trim())
  const matches = (roster.data ?? []).filter(student => normalize(student.display_name).includes(term))
  const page = Math.min(requestedPage, Math.max(1, Math.ceil(matches.length / limit)))
  return <FilterLayout>
    <FilterHeading title={t("students")} headingAs="h2" />
    <Field className="rounded-lg border p-4">
      <FieldLabel htmlFor={searchId}>{t("students:search")}</FieldLabel>
      <Input type="search" id={searchId} value={search} onChange={event => { setSearch(event.target.value); setPage(1) }} />
    </Field>
    <FilterPanel>
      <FilterResults filterKey={term} limit={limit} page={page} loading={roster.isFetching}>
        {roster.isPending ? <p role="status" className="p-4">{t("loading")}</p>
          : roster.isError ? <p role="alert" className="p-4">{t("requestError")}</p>
          : matches.length ? <ul className="divide-y divide-border">{matches.slice((page - 1) * limit, page * limit).map(student =>
            <li key={student.enrollment_id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-sm">
              <span className="font-medium">{student.display_name}</span>
              <Button type="button" size="sm" variant="outline" onClick={() => setConductStudent(student)}>
                {t("students:conduct.create")}
              </Button>
            </li>
          )}</ul>
          : <p role="status" className="p-4">{t(roster.data.length ? "students:empty" : "emptyStudents")}</p>}
      </FilterResults>
      <FilterPagination
        limit={limit}
        page={page}
        loading={roster.isFetching}
        onLimitChange={size => { setLimit(size); setPage(1) }}
        hasPrevious={page > 1}
        hasNext={page * limit < matches.length}
        previous={() => setPage(page - 1)}
        next={() => setPage(page + 1)}
      />
    </FilterPanel>
    {conductStudent && <ConductReportDialog scope={{ base, groupId, userId: token, recordId: conductStudent.record_id }}
      name={conductStudent.display_name} close={() => setConductStudent(null)} />}
  </FilterLayout>
}
