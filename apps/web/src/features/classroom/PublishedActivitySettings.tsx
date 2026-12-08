import { useTranslation } from "react-i18next"
import { Settings01Icon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"
import { Button } from "@workspace/ui/components/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
import type { Activity } from "../../services/classroom"

export function PublishedActivitySettings({ activity }: { activity: Activity }) {
  const { t, i18n } = useTranslation("classroom")
  const { content, status } = activity
  const assessment = ["exam", "quiz", "practice"].includes(content.kind)
  const date = new Intl.DateTimeFormat(i18n.language, { dateStyle: "medium", timeStyle: "short", timeZone: "America/Costa_Rica" })
  const fields = [
    [t("type"), t(content.kind)],
    [t("status"), t(status)],
    [t("opens"), date.format(new Date(content.opens_at))],
    [t("closes"), date.format(new Date(content.closes_at))],
    [t("points"), content.points],
    [t("submissionMode"), t(content.submission_mode)],
    ...(assessment ? [
      [t("duration"), content.duration_minutes],
      [t("attemptLimit"), content.max_attempts],
      [t("activityAnswerVisibility"), t(content.show_solutions_on_submit ? "activityAnswersOnSubmit" : "activityAnswersOnRelease")],
    ] : []),
  ]
  const sections = [
    [t("description"), content.description],
    [t("instructions"), content.instructions],
    [t("rubric"), content.rubric],
    [t("resourcesHint"), content.resources.join("\n")],
  ].filter(([, value]) => value)

  return <Dialog>
    <DialogTrigger render={<Button variant="outline" />}>
      <HugeiconsIcon icon={Settings01Icon} data-icon="inline-start" aria-hidden="true" />
      {t("activityConfiguration")}
    </DialogTrigger>
    <DialogContent className="max-h-[85dvh] overflow-y-auto sm:max-w-xl">
      <DialogHeader>
        <DialogTitle>{t("activityConfiguration")}</DialogTitle>
        <DialogDescription>{content.title} · {t("activitySettingsReadOnly")}</DialogDescription>
      </DialogHeader>
      <dl className="grid gap-x-5 gap-y-4 rounded-lg border bg-muted/30 p-4 sm:grid-cols-2">
        {fields.map(([label, value]) => (
          <div key={label}>
            <dt className="text-sm text-muted-foreground">{label}</dt>
            <dd className="font-medium">{value}</dd>
          </div>
        ))}
      </dl>
      {sections.map(([label, value]) => (
        <section key={label} className="grid gap-1">
          <h3 className="font-medium">{label}</h3>
          <p className="whitespace-pre-wrap wrap-anywhere text-sm">{value}</p>
        </section>
      ))}
    </DialogContent>
  </Dialog>
}
