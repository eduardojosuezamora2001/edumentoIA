import { PendingButton } from "../../components/PendingButton"
import { QuestionAnswerPreview } from "./QuestionAnswerPreview"
import { StudentPreviewToggle } from "./StudentPreviewToggle"
import {
  BinaryQuestionFields,
  EssayQuestionFields,
  MatchingQuestionFields,
  MultipleChoiceFields,
  QuestionFeedbackField,
  ShortAnswerFields,
  SingleChoiceFields,
  type Pair,
} from "./QuestionFields"
import { PreviewMedia, usePreviewMediaUrls } from "./PreviewMedia"
import { useActionConfirmation } from "../../components/WorkspaceUI"
import { useCallback, useEffect, useImperativeHandle, useRef, useState, type FormEvent } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Add01Icon, Delete02Icon, Image01Icon, MusicNote01Icon, Video01Icon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"
import { api } from "../../services/http"
import { z } from "zod"
import {
  control,
  panel,
  pathFor,
  questionSchema,
  send,
  type QuestionMedia,
  type Question,
} from "../../services/classroom"

const choiceEditors = {
  single: SingleChoiceFields,
  multiple: MultipleChoiceFields,
  binary: BinaryQuestionFields,
} as const

const mediaOptions = [
  { label: "addQuestionImage", accept: "image/png,image/jpeg", icon: Image01Icon },
  { label: "addQuestionVideo", accept: "video/mp4", icon: Video01Icon },
  { label: "addQuestionAudio", accept: "audio/mpeg,audio/wav", icon: MusicNote01Icon },
] as const
const acceptedMedia = mediaOptions.map(({ accept }) => accept).join(",")

export type QuestionDraftEditor = {
  collect: () => { body: unknown; warnings: string[] } | undefined
}

export function QuestionEditor({
  institution,
  group,
  token,
  edit,
  initial,
  onDone,
  subjectId,
  onSaved,
  onNext,
  studentPreview,
  onRegisterDraft,
  onDraftChange,
  initialPoints,
  mediaEnabled = true,
}: {
  institution: string
  group: string
  token: string
  edit: Question | null
  initial?: Question["content"]
  subjectId?: string
  onSaved?: (question: Question) => void
  onNext?: () => void
  studentPreview?: boolean
  onRegisterDraft?: (id: string, editor: QuestionDraftEditor | null) => void
  onDraftChange?: () => void
  initialPoints?: string
  mediaEnabled?: boolean
  onDone: () => void
}) {
  const { t } = useTranslation("classroom")
  const cache = useQueryClient()
  const confirmation = useActionConfirmation()
  const seed = edit?.content ?? initial
  const [media, setMedia] = useState<QuestionMedia[]>(seed?.media ?? [])
  const [previewUrls, setPreviewUrls] = useState<Record<string, string>>({})
  const signed = usePreviewMediaUrls(
    edit && mediaEnabled ? `${pathFor(institution)}/classrooms/${group}/questions/${edit.id}/media` : undefined,
    token,
    media.filter(item => !previewUrls[item.id]).map(item => item.id),
  )
  const localFiles = useRef(new Map<string, string>())
  useEffect(() => {
    const files = localFiles.current
    return () => {
      for (const url of files.values()) URL.revokeObjectURL(url)
    }
  }, [])
  const upload = useMutation({
    mutationFn: async (file: File) => {
      const result = await api(
        `${pathFor(institution)}/classrooms/${group}/question-media`,
        token,
        z.object({ id: z.guid(), kind: z.enum(["image", "audio", "video"]) }),
        { method: "POST", headers: { "Content-Type": file.type }, body: file }
      )
      return { ...result, label: file.name.slice(0, 200), play_limit: 3 }
    },
    onSuccess: (item, file) => {
      const url = URL.createObjectURL(file)
      localFiles.current.set(item.id, url)
      setPreviewUrls((current) => ({ ...current, [item.id]: url }))
      setMedia((items) => [...items, item])
    },
  })
  const [localPreview, setLocalPreview] = useState(false)
  const preview = studentPreview ?? localPreview
  const [prompt, setPrompt] = useState(seed?.prompt ?? "")
  const [invalid, setInvalid] = useState(false)
  const [missingCorrect, setMissingCorrect] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)
  const cannotUpload = upload.isPending || media.length >= 10

  function chooseMedia(accept: string) {
    const input = fileInput.current
    if (!input) return
    input.accept = accept
    input.click()
  }

  function removeMedia(id: string) {
    const url = localFiles.current.get(id)
    if (url) {
      URL.revokeObjectURL(url)
      localFiles.current.delete(id)
      setPreviewUrls((current) => {
        const next = { ...current }
        delete next[id]
        return next
      })
    } else {
      signed.forget()
    }
    setMedia((all) => all.filter((item) => item.id !== id))
  }

  const form = useRef<HTMLFormElement>(null)
  const [kind, setKind] = useState(seed?.kind === "single" && seed.options.map((option) => option.id).join(",") === "yes,no" ? "binary" : seed?.kind ?? "single")
  const [choiceRows, setChoiceRows] = useState(() =>
    seed?.options.length
      ? seed.options
      : [
          { id: "1", text: "" },
          { id: "2", text: "" },
        ]
  )
  const ChoiceEditor = kind === "single" || kind === "multiple" || kind === "binary"
    ? choiceEditors[kind]
    : undefined
  const isChoice = ChoiceEditor !== undefined
  const displayedChoices = kind === "binary"
    ? [{ id: "yes", text: t("binaryYes") }, { id: "no", text: t("binaryNo") }]
    : choiceRows
  const [correct, setCorrect] = useState<string[]>(seed?.expected ?? [])
  const [pairRows, setPairRows] = useState<Pair[]>(() => {
    const pairs = seed?.pairs ?? {}
    const categories = seed?.matching_order?.categories ?? Object.keys(pairs)
    const rows = categories.map((left) => ({
      id: crypto.randomUUID(),
      left,
      right: pairs[left] ?? "",
    }))
    return rows.length
      ? rows
      : [{ id: crypto.randomUUID(), left: "", right: "" }]
  })
  const [optionOrder, setOptionOrder] = useState<string[]>(() =>
    (seed?.matching_order?.options ?? []).flatMap((option) => {
      const row = pairRows.find(({ right }) => right === option)
      return row ? [row.id] : []
    })
  )
  const optionRows = [
    ...optionOrder.flatMap((id) => pairRows.filter((row) => row.id === id)),
    ...pairRows.filter(({ id }) => !optionOrder.includes(id)),
  ]
  const save = useMutation({
    mutationFn: ({ body }: { body: unknown; next: boolean }) =>
      send(
        `${pathFor(institution)}/classrooms/${group}/questions${edit ? `/${edit.id}/versions` : ""}`,
        token,
        questionSchema,
        body
      ),
    onSuccess: async (question, { next }) => {
      await cache.invalidateQueries({
        queryKey: ["questions", institution, group],
      })
      onSaved?.(question)
      if (next && onNext) onNext()
      else onDone()
    },
  })
  const controlledState = JSON.stringify([kind, prompt, choiceRows, correct, pairRows, optionOrder, media])
  const initialControlledState = useRef(controlledState)
  useEffect(() => {
    if (controlledState !== initialControlledState.current) onDraftChange?.()
  }, [controlledState, onDraftChange])

  function collect(formElement: HTMLFormElement) {
    if (upload.isPending) return
    const data = new FormData(formElement)
    const get = (key: string) => String(data.get(key) ?? "").trim()
    if (!z.guid().safeParse(get("subject")).success) {
      setInvalid(true)
      return
    }
    const options = isChoice
      ? displayedChoices.map(({ id, text }) => ({ id, text: text.trim() }))
      : []
    const expected = kind === "short"
      ? [...new Set([0, 1, 2, 3].map((index) => get("accepted-" + index)).filter(Boolean)
          .concat(seed?.kind === "short" ? seed.expected.slice(4) : []))]
      : options
      .filter((option) => correct.includes(option.id))
      .map((option) => option.id)
    const pairs =
      kind === "matching"
        ? Object.fromEntries(
            pairRows.map((row) => [row.left.trim(), row.right.trim()])
          )
        : {}
    if (isChoice && !expected.length) {
      setInvalid(false)
      setMissingCorrect(true)
      return
    }
    setMissingCorrect(false)
    if (kind === "matching" && Object.keys(pairs).length !== pairRows.length) {
      setInvalid(true)
      return
    }
    setInvalid(false)
    const values = {
      generation_job_id: seed?.generation_job_id ?? null,
      generation_index: seed?.generation_index ?? null,
      media,
      kind: kind === "binary" ? "single" : kind,
      prompt: get("prompt"),
      subject_id: get("subject"),
      points: Number(get("points")),
      options,
      expected,
      pairs,
      matching_order: kind === "matching" ? {
        categories: pairRows.map(({ left }) => left.trim()),
        options: optionRows.map(({ right }) => right.trim()),
      } : null,
      difficulty: seed?.difficulty ?? "medium",
      feedback: get("feedback"),
      objectives: seed?.objectives ?? [],
      state: seed?.state === "archived" ? "archived" : "approved",
    }
    const needsReview = values.state === "approved" && !!seed?.generation_job_id
    const ordered = kind === "matching" && pairRows.every(({ id }, index) => optionRows[index]?.id === id)
    return { body: values, ordered, needsReview, warnings: [
      ...(ordered ? [t("matchingOrderWarning")] : []),
      ...(needsReview ? [t("confirmQuestionReview")] : []),
    ] }
  }

  const draftId = edit?.id ?? "new"
  const registerDraft = useCallback((editor: QuestionDraftEditor | null) => {
    onRegisterDraft?.(draftId, editor)
  }, [draftId, onRegisterDraft])
  useImperativeHandle(onRegisterDraft ? registerDraft : null, () => ({
    collect: () => form.current?.checkValidity() ? collect(form.current) : undefined,
  }))

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (onRegisterDraft) return
    const next = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "next"
    const draft = collect(event.currentTarget)
    if (!draft) return
    const saveQuestion = () => save.mutate({ body: draft.body, next })
    if (draft.ordered) {
      confirmation.ask(draft.warnings.join(" "), saveQuestion, false, {
        cancel: t("modifyMatchingOrder"),
        confirm: t("keepMatchingOrder"),
      })
      return
    }
    if (draft.needsReview) confirmation.ask(t("confirmQuestionReview"), saveQuestion)
    else saveQuestion()
  }
  return (
    <section className={panel}>
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-medium">
          {t(edit ? "newVersion" : "newQuestion")}
        </h2>
        {studentPreview === undefined && (
          <StudentPreviewToggle active={preview} onToggle={() => setLocalPreview(!preview)} />
        )}
      </header>
      {preview && (
        <div className="grid gap-3 rounded-lg border p-4">
          <h3 className="font-medium">{prompt || t("prompt")}</h3>
          <QuestionAnswerPreview kind={kind} options={displayedChoices} pairs={pairRows}
            matchingOptions={optionRows.map(({ right }) => right)} />
          {media.map(item => <PreviewMedia key={item.id} media={item}
            url={previewUrls[item.id] ?? signed.urls?.[item.id]}
            loading={!!edit && signed.loading} retry={edit ? signed.retry : undefined} />)}
        </div>
      )}
      <form
        ref={form}
        onChange={onDraftChange}
        onSubmit={submit}
        className={preview ? "hidden" : "flex flex-col gap-4"}
      >
        <label>
          {t("type")}
          <select
            className={control}
            value={kind}
            onChange={(event) => {
              setKind(event.target.value)
              setCorrect([])
            }}
          >
            {["single", "multiple", "binary", "matching", "short", "essay"].map(
              (value) => (
                <option key={value} value={value}>
                  {t(value)}
                </option>
              )
            )}
          </select>
        </label>
        <label>
          {t("prompt")}
          <textarea
            className={control}
            name="prompt"
            required
            minLength={2}
            maxLength={10000}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
          />
        </label>
        <label hidden={!!subjectId}>
          {t("subject")}
          <input
            className={control}
            name="subject"
            required
            defaultValue={seed?.subject_id ?? subjectId}
          />
        </label>
        <label>
          {t("points")}
          <input
            className={control}
            name="points"
            type="number"
            min="0.01"
            step="0.01"
            max="1000"
            required
            defaultValue={initialPoints ?? seed?.points ?? "1"}
          />
        </label>
        <fieldset className={`min-w-0 grid gap-3 rounded-xl border bg-muted/30 p-4 ${media.length ? "" : "border-dashed"}`}>
          <legend>{t("questionMedia")}</legend>
          {media.length === 0 && <div className="flex flex-col items-center gap-3 py-6 text-center">
            <Button
              type="button"
              variant="outline"
              className="size-12 text-2xl"
              aria-label={t("addQuestionMedia")}
              disabled={cannotUpload}
              onClick={() => chooseMedia(acceptedMedia)}
            >
              <HugeiconsIcon icon={Add01Icon} className="size-6" aria-hidden="true" />
            </Button>
            <p className="text-sm text-muted-foreground">{t("addQuestionMedia")}</p>
          </div>}
          <input
            ref={fileInput}
            type="file"
            hidden
            accept={acceptedMedia}
            disabled={cannotUpload}
            onChange={(e) => {
              const file = e.target.files?.[0]
              if (file) upload.mutate(file)
              e.target.value = ""
            }}
          />
          {upload.isPending && <p role="status">{t("common:pendingActions.uploading")}</p>}
          {upload.isError && <p role="alert">{t("mediaError")}</p>}
          {media.map((item) => (
            <div key={item.id} className="flex min-w-0 flex-wrap items-end gap-3">
              {item.kind !== "audio" && (previewUrls[item.id] || edit) && (
                <div className="w-full overflow-hidden rounded-lg border bg-card">
                  <PreviewMedia media={item} url={previewUrls[item.id] ?? signed.urls?.[item.id]}
                    loading={!!edit && signed.loading} retry={edit ? signed.retry : undefined} />
                </div>
              )}
              <label className="min-w-0 flex-1 basis-48">
                {t("mediaLabel")}
                <input
                  className={control}
                  required
                  maxLength={200}
                  value={item.label}
                  onChange={(e) =>
                    setMedia((items) =>
                      items.map((m) =>
                        m.id === item.id ? { ...m, label: e.target.value } : m
                      )
                    )
                  }
                />
              </label>
              {item.kind === "audio" && (
                <label>
                  {t("playLimit")}
                  <input
                    type="number"
                    min="1"
                    max="100"
                    required
                    value={item.play_limit}
                    onChange={(e) =>
                      setMedia((all) =>
                        all.map((m) =>
                          m.id === item.id
                            ? { ...m, play_limit: Number(e.target.value) }
                            : m
                        )
                      )
                    }
                  />
                </label>
              )}
              <Button
                type="button"
                variant="destructive"
                size="icon-lg"
                aria-label={t("removeQuestionMediaLabel", { name: item.label || t("questionMediaFile") })}
                title={t("removeQuestionMedia")}
                onClick={() => confirmation.ask(
                  t("confirmRemoveQuestionMedia", { name: item.label || t("questionMediaFile") }),
                  () => removeMedia(item.id),
                  true,
                  { cancel: t("common:actionCancel"), confirm: t("removeQuestionMedia") },
                )}
              >
                <HugeiconsIcon icon={Delete02Icon} aria-hidden="true" />
              </Button>
            </div>
          ))}
          {media.length > 0 && (
            <div className="flex flex-wrap gap-2 border-t pt-3">
              {mediaOptions.map(({ label, accept, icon }) => (
                <Button key={label} type="button" variant="outline" disabled={cannotUpload}
                  onClick={() => chooseMedia(accept)}>
                  <HugeiconsIcon icon={icon} data-icon="inline-start" aria-hidden="true" />
                  {t(label)}
                </Button>
              ))}
            </div>
          )}
        </fieldset>
        {ChoiceEditor && (
          <ChoiceEditor
            displayedChoices={displayedChoices}
            choiceRows={choiceRows}
            setChoiceRows={setChoiceRows}
            correct={correct}
            missingCorrect={missingCorrect && !displayedChoices.some(({ id }) => correct.includes(id))}
            setCorrect={setCorrect}
          />
        )}
        {kind === "matching" && (
          <MatchingQuestionFields pairRows={pairRows} setPairRows={setPairRows}
            optionRows={optionRows} setOptionOrder={setOptionOrder} />
        )}
        {kind === "short" && (
          <ShortAnswerFields expected={seed?.kind === "short" ? seed.expected : undefined} />
        )}
        {kind === "essay" ? (
          <EssayQuestionFields feedback={seed?.feedback} />
        ) : (
          <QuestionFeedbackField feedback={seed?.feedback} />
        )}
        {!onRegisterDraft && <div className="flex flex-wrap gap-3">
          <PendingButton pending={save.isPending} pendingAction="saving" type="submit" variant="success" disabled={save.isPending || upload.isPending}>
            {t("save")}
          </PendingButton>
          {onNext && (
            <PendingButton pending={save.isPending} pendingAction="saving" type="submit" value="next" variant="success" disabled={save.isPending || upload.isPending}>
              {t("saveAndNextQuestion")}
            </PendingButton>
          )}
          <Button type="button" variant="destructive" disabled={save.isPending} onClick={onDone}>
            {t("cancel")}
          </Button>
        </div>}
        {(invalid || save.isError) && (
          <p role="alert">{t("validationError")}</p>
        )}
        {save.isSuccess && <p role="status">{t("saved")}</p>}
      </form>
      {confirmation.dialog}
    </section>
  )
}
