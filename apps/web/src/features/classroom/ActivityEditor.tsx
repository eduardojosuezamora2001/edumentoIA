import { PendingButton } from "../../components/PendingButton"
import { useActionConfirmation } from "../../components/WorkspaceUI"
import { FilterHeading, FilterLayout, FilterPanel, FilterPagination, FilterResults } from "../../components/FilterLayout"
import { Dialog, DialogContent, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
import { Field, FieldLabel } from "@workspace/ui/components/field"
import { Input } from "@workspace/ui/components/input"
import { HugeiconsIcon } from "@hugeicons/react"
import { BookOpen01Icon } from "@hugeicons/core-free-icons"
import { api } from "../../services/http"
import { z } from "zod"
import { QuestionEditor, type QuestionDraftEditor } from "./QuestionEditor"
import { StudentPreviewToggle } from "./StudentPreviewToggle"
import { NumberNav } from "./QuestionNavigation"
import { navigationSections, questionSection, questionSectionRank } from "./QuestionSections"
import { useCallback, useEffect, useId, useRef, useState, type FormEvent } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import {
  activitySchema,
  questionSchema,
  control,
  panel,
  pathFor,
  send,
  type Activity,
  type Question,
} from "../../services/classroom"

export function ActivityEditor({
  institution,
  group,
  token,
  edit,
  questions,
  onDone,
  subjectId,
  mode = "settings",
  onSaved,
  generated,
}: {
  institution: string
  group: string
  token: string
  edit: Activity | null
  questions: Question[]
  subjectId?: string
  mode?: "settings" | "questions"
  onSaved?: (activity: Activity) => void
  generated?: { kind: string; title: string; instructions?: string; questions: Question[] }
  onDone: () => void
}) {
  const { t } = useTranslation("classroom")
  const { t: academicT } = useTranslation("academic")
  const cache = useQueryClient()
  const [selection, setSelection] = useState(() => edit?.content.questions ?? generated?.questions.map(question => ({
    question_id: question.id, points: question.content.points,
  })) ?? [])
  const confirmation = useActionConfirmation()
  const editors = useRef(new Map<string, QuestionDraftEditor>())
  const registerEditor = useCallback((id: string, editor: QuestionDraftEditor | null) => {
    if (editor) editors.current.set(id, editor)
    else editors.current.delete(id)
  }, [])
  const [dirty, setDirty] = useState<string[]>([])
  const [visited, setVisited] = useState<string[]>([])
  const [adding, setAdding] = useState(false)
  const [savingQuestions, setSavingQuestions] = useState(false)
  const [questionError, setQuestionError] = useState<number | null>(null)
  const [visible, setVisible] = useState(false)
  const [preview, setPreview] = useState(false)
  const [position, setPosition] = useState(0)
  const [created, setCreated] = useState<Question[]>([])
  const [bankOpen, setBankOpen] = useState(false)
  const [bankSearch, setBankSearch] = useState("")
  const [bankLimit, setBankLimit] = useState(10)
  const [bankPage, setBankPage] = useState(1)
  const bankSearchId = useId()
  const activityFormId = useId()
  const [term, setTerm] = useState("")
  const searchPending = bankSearch.trim() !== term
  useEffect(() => {
    const timer = window.setTimeout(() => setTerm(bankSearch.trim()), 250)
    return () => window.clearTimeout(timer)
  }, [bankSearch])
  const bankPath = `${pathFor(institution)}/classrooms/${group}/questions`
  const selectedIds = [...new Set(selection.map(({ question_id }) => question_id))].sort()
  const selectedQuery = useQuery<Question[]>({
    queryKey: ["questions", institution, group, "activity-selection", token, selectedIds],
    enabled: edit !== null && mode === "questions" && selectedIds.length > 0,
    placeholderData: previous => previous,
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ limit: String(selectedIds.length) })
      for (const id of selectedIds) params.append("ids", id)
      return api(`${bankPath}?${params}`, token, z.array(questionSchema), { signal })
    },
  })
  const bankQuery = useQuery({
    queryKey: ["questions", institution, group, "activity-bank", token, term, bankPage, bankLimit],
    enabled: edit !== null && mode === "questions" && bankOpen && !searchPending,
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({
        limit: String(bankLimit + 1), offset: String((bankPage - 1) * bankLimit), approved_only: "true",
      })
      if (term) params.set("search", term)
      return api(`${bankPath}?${params}`, token, z.array(questionSchema), { signal })
    },
  })
  const bank = [...questions, ...(generated?.questions ?? []), ...(bankQuery.data ?? []), ...(selectedQuery.data ?? []), ...created]
  const matches = bankQuery.data ?? []
  const bankById = new Map(bank.map((question) => [question.id, question]))
  const sectionOf = (id: string) => questionSection(bankById.get(id)?.content)
  const orderedSelection = [...selection].sort((a, b) =>
    questionSectionRank(sectionOf(a.question_id)) - questionSectionRank(sectionOf(b.question_id))
  )
  const sections = navigationSections([
    ...orderedSelection.map(({ question_id }) => sectionOf(question_id)),
    ...(adding ? ["newQuestion"] : []),
  ])
  const index = Math.min(position, Math.max(0, orderedSelection.length - (adding ? 0 : 1)))
  const activeEditor = orderedSelection[index]?.question_id ?? (adding ? "new" : undefined)
  const [kind, setKind] = useState(edit?.content.kind ?? generated?.kind ?? "quiz")
  const assessment = ["practice", "quiz", "exam"].includes(kind)
  const editingQuestions = edit !== null && mode !== "settings"
  const examGuideline = useQuery({
    queryKey: ["classroom-exam-guideline", institution, group, token],
    queryFn: ({ signal }) => api(`${pathFor(institution)}/classrooms/${group}/exam-guideline`, token, z.object({
      required: z.boolean(),
      guideline: z.object({ id: z.guid(), number: z.number(), title: z.string(), source_url: z.url(), published_at: z.string(), size: z.number() }).nullable(),
    }), { signal }),
    enabled: kind === "exam" && !editingQuestions,
  })
  const examGuidelineUnavailable = !editingQuestions && kind === "exam" && (
    examGuideline.isPending || examGuideline.isError ||
    (examGuideline.data?.required === true && !examGuideline.data.guideline)
  )
  const total =
    selection.reduce(
      (sum, item) => sum + Math.round(Number(item.points) * 100),
      0
    ) / 100
  const [invalid, setInvalid] = useState(false)
  const save = useMutation({
    mutationFn: (data: unknown) =>
      edit
        ? send(
            `${pathFor(institution)}/activities/${edit.id}?publish_now=${visible}`,
            token,
            activitySchema,
            { revision: edit.revision, content: data },
            "PUT"
          )
        : send(
            `${pathFor(institution)}/classrooms/${group}/activities?publish_now=${visible}`,
            token,
            activitySchema,
            data
          ),
    onSuccess: async (activity) => {
      await cache.invalidateQueries({
        queryKey: ["classroom", institution, group],
      })
      if (onSaved) onSaved(activity)
      else onDone()
    },
  })
  function saveQuestions() {
    if (!edit || savingQuestions || save.isPending) return
    const ids = [...orderedSelection.map(({ question_id }) => question_id), ...(adding ? ["new"] : [])]
    const pending: { id: string; index: number; draft: NonNullable<ReturnType<QuestionDraftEditor["collect"]>> }[] = []
    setQuestionError(null)
    for (const [index, id] of ids.entries()) {
      if (!dirty.includes(id)) continue
      const draft = editors.current.get(id)?.collect()
      if (!draft) {
        setPreview(false)
        selectQuestion(index)
        setQuestionError(index + 1)
        return
      }
      pending.push({ id, index, draft })
    }
    async function persist() {
      if (!edit) return
      setSavingQuestions(true)
      let nextSelection = [...orderedSelection]
      const savedSections = new Map(orderedSelection.map(({ question_id }) => [question_id, sectionOf(question_id)]))
      try {
        for (const { id, index, draft } of pending) {
          try {
            const question = await send(
              `${pathFor(institution)}/classrooms/${group}/questions${id === "new" ? "" : `/${id}/versions`}`,
              token, questionSchema, draft.body,
            )
            const entry = { question_id: question.id, points: question.content.points }
            savedSections.set(question.id, questionSection(question.content))
            nextSelection = id === "new" ? [...nextSelection, entry] :
              nextSelection.map((item) => item.question_id === id ? entry : item)
            setCreated((items) => [question, ...items])
            setSelection(nextSelection)
            setDirty((items) => items.filter((item) => item !== id))
            if (id === "new") setAdding(false)
          } catch {
            selectQuestion(index)
            setQuestionError(index + 1)
            return
          }
        }
        nextSelection.sort((a, b) =>
          questionSectionRank(savedSections.get(a.question_id) ?? "") -
          questionSectionRank(savedSections.get(b.question_id) ?? "")
        )
        await save.mutateAsync({
          ...edit.content,
          points: nextSelection.length ? nextSelection.reduce(
            (sum, item) => sum + Math.round(Number(item.points) * 100), 0
          ) / 100 : edit.content.points,
          questions: nextSelection,
        })
      } catch {
        // The activity mutation displays its error and can be retried.
      } finally {
        setSavingQuestions(false)
        void cache.invalidateQueries({ queryKey: ["questions", institution, group] })
      }
    }
    if (!pending.length) {
      void persist()
      return
    }
    const numbers = pending.map(({ index }) => index + 1).join(", ")
    const warnings = [...new Set(pending.flatMap(({ draft }) => draft.warnings))]
    confirmation.ask([t("confirmModifiedQuestions", { numbers }), ...warnings].join(" "), () => void persist())
  }

  function selectQuestion(next: number) {
    if (activeEditor) setVisited((items) => items.includes(activeEditor) ? items : [...items, activeEditor])
    setPosition(next)
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (examGuidelineUnavailable) return
    if (editingQuestions) {
      saveQuestions()
      return
    }
    const data = new FormData(event.currentTarget)
    const get = (key: string) => String(data.get(key) ?? "")
    const opens = new Date(get("opens")),
      closes = new Date(get("closes"))
    if (!Number.isFinite(opens.getTime()) || !(closes > opens)) {
      setInvalid(true)
      return
    }
    setInvalid(false)
    save.mutate({
      title: get("title"),
      kind,
      description: get("description"),
      instructions: get("instructions"),
      opens_at: opens.toISOString(),
      closes_at: closes.toISOString(),
      points: Number(get("points")),
      duration_minutes: Number(get("duration")),
      max_attempts: Number(get("attempts")),
      show_solutions_on_submit: assessment && data.has("show-solutions"),
      submission_mode: get("mode"),
      rubric: get("rubric"),
      resources: get("resources").split("\n").filter(Boolean),
      questions: assessment ? orderedSelection : [],
    })
  }
  const localDate = (value?: string) =>
    value
      ? new Date(
          new Date(value).getTime() -
            new Date(value).getTimezoneOffset() * 60000
        )
          .toISOString()
          .slice(0, 16)
      : ""
  return (
    <section className={panel} inert={savingQuestions || undefined} aria-busy={savingQuestions}>
      <header className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="text-lg font-medium">
        {t(editingQuestions ? "activityQuestions" : edit ? "activityConfiguration" : "newActivity")}
      </h2>
        {editingQuestions && !preview && (
          <Dialog open={bankOpen} onOpenChange={setBankOpen}>
            <DialogTrigger render={<Button type="button" variant="outline" />}>
              <HugeiconsIcon icon={BookOpen01Icon} data-icon="inline-start" aria-hidden="true" />
              {t("questions")}
            </DialogTrigger>
            <DialogContent className="max-h-[90dvh] overflow-auto sm:max-w-3xl">
              <DialogTitle className="sr-only">{t("questions")}</DialogTitle>
              <FilterLayout>
                <FilterHeading title={t("questions")} headingAs="h2" />
                <Field>
                  <FieldLabel htmlFor={bankSearchId}>{t("searchQuestionBank")}</FieldLabel>
                  <Input id={bankSearchId} type="search" maxLength={200} value={bankSearch}
                    onChange={(event) => { setBankSearch(event.target.value); setBankPage(1) }} />
                </Field>
                <FilterPanel>
                  <FilterResults filterKey={term} limit={bankLimit} page={bankPage} loading={bankQuery.isFetching || searchPending}>
                    {bankQuery.isPending || searchPending ? <p role="status" className="p-4">{t("loading")}</p>
                      : bankQuery.isError ? <p role="alert" className="p-4">{t("requestError")}</p>
                      : matches.length ? matches.slice(0, bankLimit).map((question) => {
                        const entry = selection.find(
                          (item) => item.question_id === question.id
                        )
                        return (
                          <div
                            key={question.id}
                            className="flex flex-wrap items-center gap-3 border-b border-border px-4 py-3"
                          >
                            <label className="flex flex-1 gap-2">
                              <input
                                type="checkbox"
                                checked={!!entry}
                                onChange={(event) => {
                                  const checked = event.currentTarget.checked
                                  if (!checked) setDirty((ids) => ids.filter((id) => id !== question.id))
                                  setSelection((current) =>
                                    checked
                                      ? current.some((item) => item.question_id === question.id) ? current : [
                                          ...current,
                                          {
                                            question_id: question.id,
                                            points: question.content.points,
                                          },
                                        ]
                                      : current.filter(
                                          (item) => item.question_id !== question.id
                                        )
                                  )
                                }}
                              />
                              <span>{question.content.prompt}{entry && <span className="ml-2 text-sm text-success">{t("questionInActivity")}</span>}</span>
                            </label>
                          </div>
                        )
                      })
                      : <p className="p-4">{t(term ? "noMatchingQuestions" : "emptyQuestions")}</p>}
                  </FilterResults>
                  <FilterPagination
                    limit={bankLimit}
                    page={bankPage}
                    loading={bankQuery.isFetching || searchPending}
                    onLimitChange={(limit) => { setBankLimit(limit); setBankPage(1) }}
                    hasPrevious={bankPage > 1}
                    hasNext={matches.length > bankLimit}
                    previous={() => setBankPage((page) => page - 1)}
                    next={() => setBankPage((page) => page + 1)}
                  />
                </FilterPanel>
              </FilterLayout>
            </DialogContent>
          </Dialog>
        )}
      </header>
      {editingQuestions && (
        <div className="flex flex-wrap items-start justify-between gap-3">
        <NumberNav
          count={selection.length + Number(adding)}
          sections={sections}
          current={index}
          select={selectQuestion}
          status={(position) => {
            const id = orderedSelection[position]?.question_id
            return !id || dirty.includes(id) ? "pending" : "ready"
          }}
        />
        <div className="ml-auto">
          <StudentPreviewToggle active={preview} onToggle={() => setPreview(!preview)} />
        </div>
        </div>
      )}
      <form
        id={activityFormId}
        className="flex flex-col gap-4"
        onSubmit={submit}
      >
        {editingQuestions && (
          <fieldset className="flex flex-col gap-3">
            <legend className="sr-only">{t("activityQuestions")}</legend>
            <p className="text-sm text-muted-foreground">{t("questionSectionsHint")}</p>
            {!preview && !adding && (
              <Button type="button" variant="outline" onClick={() => {
                selectQuestion(selection.length)
                setAdding(true)
              }}>
                {t("newQuestion")}
              </Button>
            )}
            {!preview && selection.length > 1 && (
              <details>
                <summary className="cursor-pointer">
                  {t("questionOrder")}
                </summary>
                <ol>
                  {orderedSelection.map((item, index) => {
                    const section = sectionOf(item.question_id)
                    const previous = orderedSelection[index - 1]
                    const startsSection = !previous || sectionOf(previous.question_id) !== section
                    return (
                    <li key={item.question_id} className="py-1">
                      {startsSection && <h3 className="mb-2 mt-3 text-sm font-semibold">{t(section)}</h3>}
                      <div className="flex items-center justify-between gap-2">
                      <span>
                        {index + 1}.{" "}
                        {
                          bankById.get(item.question_id)?.content.prompt
                        }
                      </span>
                      <Button
                        type="button"
                        variant="outline"
                        disabled={startsSection}
                        onClick={() =>
                          setSelection((current) => {
                            const next = [...current]
                            const previous = orderedSelection[index - 1]
                            if (!previous) return current
                            const from = next.findIndex(({ question_id }) => question_id === item.question_id)
                            const to = next.findIndex(({ question_id }) => question_id === previous.question_id)
                            if (from < 0 || to < 0) return current
                            ;[next[from], next[to]] = [next[to]!, next[from]!]
                            return next
                          })
                        }
                      >
                        {t("moveUp")}
                      </Button>
                      </div>
                    </li>
                    )
                  })}
                </ol>
              </details>
            )}
          </fieldset>
        )}
        {!editingQuestions && (<>
        <label>
          {t("title")}
          <input
            className={control}
            name="title"
            minLength={2}
            maxLength={200}
            required
            defaultValue={edit?.content.title ?? generated?.title}
          />
        </label>
        <label>
          {t("type")}
          <select
            className={control}
            value={kind}
            onChange={(event) => setKind(event.target.value)}
          >
            {[
              "material",
              "assignment",
              "project",
              "practice",
              "quiz",
              "exam",
            ].map((value) => (
              <option key={value} value={value} disabled={!!generated?.questions.length && !["practice", "quiz", "exam"].includes(value)}>
                {t(value)}
              </option>
            ))}
          </select>
        </label>
        <fieldset className="grid gap-4 rounded-lg border p-4 sm:grid-cols-2">
          <legend className="px-1 font-medium">{t("activitySettings")}</legend>
          {assessment && (
            <label className="flex items-center gap-2 sm:col-span-2">
              <input type="checkbox" name="show-solutions" defaultChecked={edit?.content.show_solutions_on_submit} />
              {t("showSolutionsOnSubmit")}
            </label>
          )}
          <label>
            {t("description")}
            <textarea
              className={control}
              name="description"
              defaultValue={edit?.content.description}
            />
          </label>
          <label>
            {t("instructions")}
            <textarea
              className={control}
              name="instructions"
              defaultValue={edit?.content.instructions ?? generated?.instructions}
            />
          </label>
          <div className="grid gap-4 sm:grid-cols-2">
            <label>
              {t("opens")}
              <input
                className={control}
                type="datetime-local"
                name="opens"
                required
                defaultValue={localDate(edit?.content.opens_at)}
              />
            </label>
            <label>
              {t("closes")}
              <input
                className={control}
                type="datetime-local"
                name="closes"
                required
                defaultValue={localDate(edit?.content.closes_at)}
              />
            </label>
          </div>
          <label>
            {t("points")}
            <input
              className={control}
              type="number"
              min="0"
              step="0.01"
              max="10000"
              name="points"
              required
              key={assessment && selection.length ? total : "manual"}
              readOnly={assessment && !!selection.length}
              defaultValue={
                assessment && selection.length
                  ? total
                  : (edit?.content.points ?? "0")
              }
            />
          </label>
          <label>
            {t("duration")}
            <input
              className={control}
              type="number"
              min="1"
              max="480"
              name="duration"
              required
              defaultValue={edit?.content.duration_minutes ?? 60}
            />
          </label>
          <label>
            {t("attemptLimit")}
            <input
              className={control}
              type="number"
              min="1"
              max="10"
              name="attempts"
              required
              defaultValue={edit?.content.max_attempts ?? 1}
            />
          </label>
          <label>
            {t("submissionMode")}
            <select
              className={control}
              name="mode"
              defaultValue={edit?.content.submission_mode ?? "individual"}
            >
              <option value="individual">{t("individual")}</option>
              <option value="team">{t("team")}</option>
            </select>
          </label>
          <label>
            {t("rubric")}
            <textarea
              className={control}
              name="rubric"
              defaultValue={edit?.content.rubric}
            />
          </label>
          <label>
            {t("resourcesHint")}
            <textarea
              className={control}
              name="resources"
              defaultValue={edit?.content.resources.join("\n")}
            />
          </label>
        </fieldset>
        {kind === "exam" && examGuideline.data?.required && examGuideline.data.guideline && <aside className="grid gap-2 rounded-lg border border-primary/30 bg-primary/5 p-4">
          <h3 className="font-medium">{academicT("examGuidelineTitle")} · v{examGuideline.data.guideline.number}</h3>
          <p className="text-sm text-muted-foreground">{academicT("examGuidelineTeacherNotice")}</p>
          <a className="w-fit text-sm text-primary underline underline-offset-4" href={examGuideline.data.guideline.source_url} target="_blank" rel="noreferrer">{academicT("examGuidelineOpenOfficial")}</a>
        </aside>}
        {kind === "exam" && examGuideline.isError && <p role="alert" className="text-sm text-destructive">{t("requestError")}</p>}
        {kind === "exam" && examGuideline.data?.required && !examGuideline.data.guideline && <aside role="note" className="grid gap-2 rounded-lg border border-warning/40 bg-warning/10 p-4">
          <p className="text-sm">{academicT("examGuidelineManualMissing")}</p>
          <a className="w-fit text-sm text-primary underline underline-offset-4" href="https://cajadeherramientas.mep.go.cr/faro_referencias/4_ref_apoyos_eval/componentes/pruebas/lineamientos_prueba_escrita.pdf" target="_blank" rel="noreferrer">{academicT("examGuidelineOpenOfficial")}</a>
        </aside>}
        </>)}
        {edit && !editingQuestions && <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={visible}
            onChange={(e) => setVisible(e.target.checked)}
          />
          {t("visibleOnSave")}
        </label>}
        {!editingQuestions && <div className="flex gap-3">
          <PendingButton pending={save.isPending || savingQuestions} pendingAction="publishing" type="submit" disabled={examGuidelineUnavailable}>
            {t(!edit ? "newActivity" : visible ? "publish" : "saveDraft")}
          </PendingButton>
          <Button type="button" variant="outline" onClick={onDone}>
            {t("cancel")}
          </Button>
        </div>}
        {(invalid || save.isError) && (
          <p role="alert">{t("validationError")}</p>
        )}
      </form>
      {editingQuestions && [...selection.map(({ question_id }) => question_id), ...(adding ? ["new"] : [])].map((id) => {
        if (id !== activeEditor && !visited.includes(id)) return null
        const question = bankById.get(id)
        if (id !== "new" && !question) return id === activeEditor
          ? <p key={id} role="status">{t(selectedQuery.isFetching ? "loading" : "requestError")}</p>
          : null
        return (
          <div key={id} hidden={id !== activeEditor}>
            <QuestionEditor
              institution={institution}
              group={group}
              token={token}
              edit={question ?? null}
              mediaEnabled={id === activeEditor}
              initialPoints={selection.find((item) => item.question_id === id)?.points}
              subjectId={subjectId}
              studentPreview={preview}
              onDone={onDone}
              onRegisterDraft={registerEditor}
              onDraftChange={() => setDirty((ids) => ids.includes(id) ? ids : [...ids, id])}
            />
          </div>
        )
      })}
      {editingQuestions && (
        <div className="flex flex-wrap gap-3">
          <PendingButton pending={save.isPending || savingQuestions} pendingAction="saving" type="submit" form={activityFormId} variant="success">
            {t("saveDraft")}
          </PendingButton>
          <Button type="button" variant="destructive" onClick={onDone}>
            {t("cancel")}
          </Button>
        </div>
      )}
      {questionError !== null && <p role="alert">{t("activityQuestionSaveError", { number: questionError })}</p>}
      {confirmation.dialog}
    </section>
  )
}
