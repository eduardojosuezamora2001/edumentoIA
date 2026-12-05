import { MatchingQuestion } from "./MatchingBoard"
import { useId, useState } from "react"
import { useTranslation } from "react-i18next"
import { control, type Question } from "../../services/classroom"

type PreviewProps = {
  kind: Question["content"]["kind"] | "binary"
  options: readonly { id: string; text: string }[]
  pairs: readonly { id: string; left: string; right: string }[]
  matchingOptions?: readonly string[]
}

export function QuestionAnswerPreview({ kind, options, pairs, matchingOptions }: PreviewProps) {
  const { t } = useTranslation("classroom")
  const group = useId()
  const [links, setLinks] = useState<Record<string, string>>({})

  if (kind === "matching") {
    return (
      <MatchingQuestion
        left={[...new Set(pairs.map(({ left }) => left).filter(Boolean))]}
        right={[...new Set((matchingOptions ?? pairs.map(({ right }) => right).sort()).filter(Boolean))]}
        value={links}
        onChange={setLinks}
      />
    )
  }

  if (kind === "short" || kind === "essay") {
    return (
      <textarea
        aria-label={t("answer")}
        className={control}
        rows={kind === "short" ? 1 : 5}
      />
    )
  }

  return (
    <fieldset className="grid gap-3 sm:grid-cols-2">
      <legend className="sr-only">{t("answer")}</legend>
      {options.map(({ id, text }, index) => (
        <label key={id} className="flex min-w-0 items-center gap-3 rounded-xl border bg-muted/40 p-3">
          <input type={kind === "multiple" ? "checkbox" : "radio"} name={group} />
          <span className="min-w-0 break-words">{text || t("questionNumber", { number: index + 1 })}</span>
        </label>
      ))}
    </fieldset>
  )
}
