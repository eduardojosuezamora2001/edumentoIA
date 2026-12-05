import { MatchingBoard } from "./MatchingBoard"
import type { Dispatch, SetStateAction } from "react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { control } from "../../services/classroom"

type Choice = { id: string; text: string }
export type Pair = { id: string; left: string; right: string }

type ChoiceFieldsProps = {
  displayedChoices: Choice[]
  choiceRows: Choice[]
  setChoiceRows: Dispatch<SetStateAction<Choice[]>>
  correct: string[]
  missingCorrect?: boolean
  setCorrect: Dispatch<SetStateAction<string[]>>
}

function ChoiceFields({
  kind,
  displayedChoices,
  choiceRows,
  setChoiceRows,
  correct,
  missingCorrect,
  setCorrect,
}: ChoiceFieldsProps & { kind: "single" | "multiple" | "binary" }) {
  const { t } = useTranslation("classroom")
  return (
    <fieldset className="grid gap-3 sm:grid-cols-2">
      <legend className="mb-2 font-medium">{t("correctChoice")}</legend>
      {missingCorrect && (
        <p role="alert" className="text-sm text-destructive sm:col-span-2">
          {t("missingCorrectAnswer")}
        </p>
      )}
      {displayedChoices.map((row, i) => (
        <div key={row.id} className={["flex min-w-0 flex-wrap items-center gap-3 rounded-xl border p-3", correct.includes(row.id) ? (kind === "binary" && row.id === "no" ? "border-destructive bg-destructive/15" : "border-success bg-success/15") : "bg-muted/40"].join(" ")}>
          <label className="order-2 relative grid size-11 shrink-0 cursor-pointer place-items-center">
          <input
            className="peer sr-only"
            aria-invalid={missingCorrect || undefined}
            aria-label={`${t("correctChoice")} ${i + 1}`}
            type={kind === "multiple" ? "checkbox" : "radio"}
            name="correct"
            checked={correct.includes(row.id)}
            onChange={(e) =>
              setCorrect(
                kind !== "multiple"
                  ? [row.id]
                  : e.target.checked
                    ? [...correct, row.id]
                    : correct.filter((id) => id !== row.id)
              )
            }
          />
          <span aria-hidden="true" className="grid size-10 place-items-center rounded-full border-2 border-muted-foreground text-xl font-bold text-transparent peer-checked:border-current peer-checked:bg-success/15 peer-checked:text-success peer-focus-visible:ring-2 peer-focus-visible:ring-ring">✓</span>
          </label>
          <input
            required
            maxLength={2000}
            aria-label={`${t("answer")} ${i + 1}`}
            className={`${control} min-w-0 basis-0 grow`}
            readOnly={kind === "binary"} value={row.text}
            onChange={(e) =>
              setChoiceRows((rows) =>
                rows.map((r) =>
                  r.id === row.id ? { ...r, text: e.target.value } : r
                )
              )
            }
          />
          <Button
            type="button"
            variant="ghost"
            className="order-3"
            hidden={kind === "binary"} disabled={choiceRows.length <= 2}
            onClick={() =>
              setChoiceRows((rows) => rows.filter((r) => r.id !== row.id))
            }
          >
            {t("removeMedia")}
          </Button>
        </div>
      ))}
      <Button
        type="button"
        variant="outline"
        hidden={kind === "binary"} disabled={choiceRows.length >= 30}
        onClick={() =>
          setChoiceRows((rows) => [
            ...rows,
            { id: crypto.randomUUID(), text: "" },
          ])
        }
      >
        {t("addChoice")}
      </Button>
    </fieldset>
  )
}

export function SingleChoiceFields(props: ChoiceFieldsProps) {
  return <ChoiceFields {...props} kind="single" />
}

export function MultipleChoiceFields(props: ChoiceFieldsProps) {
  return <ChoiceFields {...props} kind="multiple" />
}

export function BinaryQuestionFields(props: ChoiceFieldsProps) {
  return <ChoiceFields {...props} kind="binary" />
}

export function MatchingQuestionFields({
  pairRows,
  setPairRows,
  optionRows,
  setOptionOrder,
}: {
  pairRows: Pair[]
  setPairRows: Dispatch<SetStateAction<Pair[]>>
  optionRows: Pair[]
  setOptionOrder: (ids: string[]) => void
}) {
  const { t } = useTranslation("classroom")
  function reorder(side: "left" | "right", source: string, target: string) {
    const rows = [...(side === "left" ? pairRows : optionRows)]
    const from = rows.findIndex(({ id }) => id === source)
    const to = rows.findIndex(({ id }) => id === target)
    const row = rows[from]
    if (!row || to < 0 || from === to) return
    rows.splice(from, 1)
    rows.splice(to, 0, row)
    if (side === "left") {
      setOptionOrder(optionRows.map(({ id }) => id))
      setPairRows(rows)
    } else {
      setOptionOrder(rows.map(({ id }) => id))
    }
  }

  function shuffleOptions() {
    const ids = optionRows.map(({ id }) => id)
    for (let index = ids.length - 1; index > 0; index--) {
      const other = Math.floor(Math.random() * (index + 1))
      ;[ids[index], ids[other]] = [ids[other]!, ids[index]!]
    }
    if (ids.every((id, index) => pairRows[index]?.id === id) ||
      ids.every((id, index) => optionRows[index]?.id === id)) {
      ids.push(ids.shift()!)
    }
    if (ids.every((id, index) => pairRows[index]?.id === id)) {
      ids.push(ids.shift()!)
    }
    setOptionOrder(ids)
  }

  return (
    <fieldset className="grid gap-2">
      <legend>{t("matching")}</legend>
      <Button type="button" variant="outline" className="ml-auto"
        disabled={optionRows.length < 2} onClick={shuffleOptions}>
        {t("shuffleMatchingOptions")}
      </Button>
      <MatchingBoard
        onReorder={reorder}
        links={pairRows.map(({ id }) => ({ left: id, right: id }))}
        left={pairRows.map((row, index) => ({
          id: row.id,
          linked: true,
          content: <label className="flex flex-1 flex-col gap-1">
            <span className="text-xs text-muted-foreground">{t("matchingCategories")} {index + 1}</span>
            <textarea required className={control} rows={2} value={row.left}
              onChange={({ target: { value } }) => setPairRows((rows) =>
                rows.map((item) => item.id === row.id ? { ...item, left: value } : item)
              )} />
          </label>,
        }))}
        right={optionRows.map((row, index) => ({
          id: row.id,
          linked: true,
          content: <>
            <label className="flex flex-1 flex-col gap-1">
              <span className="text-xs text-muted-foreground">{t("matchingOptions")} {index + 1}</span>
              <textarea required className={control} rows={2} value={row.right}
                onChange={({ target: { value } }) => setPairRows((rows) =>
                  rows.map((item) => item.id === row.id ? { ...item, right: value } : item)
                )} />
            </label>
            <div className="flex flex-wrap gap-1">
              {([-1, 1] as const).map((offset) => (
                <Button key={offset} type="button" size="sm" variant="outline"
                  aria-label={t(offset < 0 ? "moveMatchingOptionUp" : "moveMatchingOptionDown", { option: index + 1 })}
                  disabled={offset < 0 ? index === 0 : index === optionRows.length - 1}
                  onClick={() => {
                    const target = optionRows[index + offset]
                    if (target) reorder("right", row.id, target.id)
                  }}>
                  <span aria-hidden="true">{offset < 0 ? "↑" : "↓"}</span>
                </Button>
              ))}
            </div>
            <Button type="button" variant="ghost" size="sm" className="self-start"
              disabled={pairRows.length <= 1}
              onClick={() => setPairRows((rows) => rows.filter((item) => item.id !== row.id))}>
              {t("removeMedia")}
            </Button>
          </>,
        }))}
      />
      <Button
        type="button"
        variant="outline"
        disabled={pairRows.length >= 30}
        onClick={() =>
          setPairRows((rows) => [
            ...rows,
            { id: crypto.randomUUID(), left: "", right: "" },
          ])
        }
      >
        {t("addPair")}
      </Button>
    </fieldset>
  )
}

export function ShortAnswerFields({ expected }: { expected?: string[] }) {
  const { t } = useTranslation("classroom")
  return (
    <fieldset className="grid gap-3 rounded-xl border bg-muted/40 p-4 sm:grid-cols-3">
      <legend className="font-medium">{t("acceptedAnswers")}</legend>
      <p className="text-sm text-muted-foreground sm:col-span-3">{t("acceptedAnswersHint")}</p>
      {[0, 1, 2, 3].map((index) => (
        <label key={index} className={index === 0 ? "sm:col-span-3" : undefined}>
          {index === 0 ? t("answer") : t("alternativeAnswer", { index })}
          <input
            className={control}
            name={"accepted-" + index}
            maxLength={2000}
            defaultValue={expected?.[index]}
          />
        </label>
      ))}
    </fieldset>
  )
}

export function QuestionFeedbackField({ feedback }: { feedback?: string }) {
  const { t } = useTranslation("classroom")
  return (
    <label>
      {t("feedback")}
      <textarea
        className={control}
        name="feedback"
        defaultValue={feedback}
      />
    </label>
  )
}

export function EssayQuestionFields({ feedback }: { feedback?: string }) {
  return <QuestionFeedbackField feedback={feedback} />
}
