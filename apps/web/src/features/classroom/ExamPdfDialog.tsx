import { useRef, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@workspace/ui/components/dialog"
import { z } from "zod"
import { api } from "../../services/http"
import { attemptSchema, pathFor, type Activity } from "../../services/classroom"
import { examPrintDocument, type ExamPrintFields } from "./examPrintDocument"

const examDocumentSchema = z.object({
  questions: attemptSchema.shape.questions,
  document: z.object({
    institution: z.string(),
    subject: z.string(),
    teacher: z.string().nullable(),
    period: z.string(),
    level: z.string().nullable(),
    section: z.string(),
    objectives: z.array(z.string()),
  }),
})

type ExamDocument = z.infer<typeof examDocumentSchema>

export function ExamPdfDialog({ institution, activity, token }: {
  institution: string
  activity: Activity
  token: string
}) {
  const { t } = useTranslation("classroom")
  const [open, setOpen] = useState(false)
  const query = useQuery({
    queryKey: ["exam-print-document", institution, activity.id, activity.revision, token],
    enabled: open,
    queryFn: ({ signal }) => api(
      `${pathFor(institution)}/activities/${activity.id}/preview?exam_document=true`,
      token,
      examDocumentSchema,
      { signal },
    ),
  })

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger render={<Button type="button" variant="outline" />}>
        {t("examDownloadPdf")}
      </DialogTrigger>
      <DialogContent className="max-h-[92dvh] overflow-auto sm:max-w-6xl">
        <DialogHeader>
          <DialogTitle>{t("examPdfPreview")}</DialogTitle>
          <DialogDescription>{t("examPdfDescription")}</DialogDescription>
        </DialogHeader>
        {open && (query.isPending ? <p role="status">{t("loading")}</p>
          : query.isError ? (
            <div className="flex flex-wrap items-center gap-3">
              <p role="alert">{t("requestError")}</p>
              <Button type="button" variant="outline" onClick={() => void query.refetch()}>{t("examPdfRetry")}</Button>
            </div>
          ) : <ExamPdfEditor key={activity.revision} activity={activity} data={query.data} />)}
      </DialogContent>
    </Dialog>
  )
}

function ExamPdfEditor({ activity, data }: { activity: Activity; data: ExamDocument }) {
  const { t, i18n } = useTranslation("classroom")
  const frame = useRef<HTMLIFrameElement>(null)
  const [loaded, setLoaded] = useState("")
  const fields: ExamPrintFields = {
    institution: data.document.institution,
    subject: data.document.subject,
    teacher: data.document.teacher ?? "",
    period: data.document.period,
    level: data.document.level ?? "",
    section: data.document.section,
    date: activity.content.closes_at ? new Intl.DateTimeFormat(i18n.resolvedLanguage ?? "es-CR", { dateStyle: "long", timeZone: "America/Costa_Rica" }).format(new Date(activity.content.closes_at)) : "",
    objectives: data.document.objectives.join("\n"),
    instructions: [t("examDefaultInstructions"), activity.content.instructions].filter(Boolean).join("\n\n"),
    resources: activity.content.resources.join("\n"),
    rubric: activity.content.rubric,
  }
  const html = examPrintDocument({
    title: activity.content.title,
    duration: activity.content.duration_minutes,
    points: activity.content.points,
    fields,
    questions: data.questions,
    language: i18n.resolvedLanguage ?? "es-CR",
    label: (key) => t(key),
  })

  return (
    <>
      <iframe
        ref={frame}
        title={t("examPdfPreview")}
        sandbox="allow-same-origin allow-modals"
        srcDoc={html}
        onLoad={() => setLoaded(html)}
        className="h-[62dvh] w-full rounded-md border bg-white"
      />
      <div className="flex justify-end">
        <Button type="button" disabled={loaded !== html} onClick={() => frame.current?.contentWindow?.print()}>
          {t("examPrintPdf")}
        </Button>
      </div>
    </>
  )
}
