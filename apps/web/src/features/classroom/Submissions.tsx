import { PendingButton } from "../../components/PendingButton"
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { api } from "../../services/http"
import { control, pathFor, send } from "../../services/classroom"

export function Submissions({
  institution,
  activity,
  token,
  teacher,
}: {
  institution: string
  activity: string
  token: string
  teacher: boolean
}) {
  const { t } = useTranslation("classroom")
  const cache = useQueryClient()
  const rows = useQuery({
    queryKey: ["submissions", activity],
    queryFn: () =>
      api(
        `${pathFor(institution)}/activities/${activity}/submissions`,
        token,
        z.array(
          z.object({
            id: z.guid(),
            owner_id: z.guid(),
            content: z.object({
              text: z.string(),
              mode: z.string(),
              grade: z
                .object({
                  points: z.string(),
                  feedback: z.string(),
                  release: z.boolean(),
                })
                .optional(),
            }),
          })
        )
      ),
  })
  const grade = useMutation({
    mutationFn: ({
      id,
      ...data
    }: {
      id: string
      points: number
      feedback: string
      release: boolean
    }) =>
      send(
        `${pathFor(institution)}/submissions/${id}/grade`,
        token,
        z.object({ status: z.string() }),
        data,
        "PUT"
      ),
    onSuccess: () =>
      cache.invalidateQueries({ queryKey: ["submissions", activity] }),
  })
  return (
    <details>
      <summary className="cursor-pointer underline">{t("submissions")}</summary>
      {rows.isPending ? (
        <p role="status">{t("loading")}</p>
      ) : rows.isError ? (
        <p role="alert">{t("requestError")}</p>
      ) : (
        <ul className="divide-y divide-border">
          {rows.data.map((row) => (
            <li key={row.id} className="flex flex-col gap-3 py-4">
              <p className="text-sm break-all text-muted-foreground">
                {row.owner_id}
              </p>
              <p className="whitespace-pre-wrap">{row.content.text}</p>
              {row.content.grade && (
                <p>
                  {t("score")}: {row.content.grade.points} ·{" "}
                  {row.content.grade.feedback}
                </p>
              )}
              {teacher && (
                <form
                  className="flex flex-col gap-3"
                  onSubmit={(event) => {
                    event.preventDefault()
                    const values = new FormData(event.currentTarget)
                    grade.mutate({
                      id: row.id,
                      points: Number(values.get("points")),
                      feedback: String(values.get("feedback")),
                      release: values.get("release") === "on",
                    })
                  }}
                >
                  <label>
                    {t("score")}
                    <input
                      className={control}
                      type="number"
                      min="0"
                      step="0.01"
                      name="points"
                      required
                    />
                  </label>
                  <label>
                    {t("feedback")}
                    <textarea className={control} name="feedback" required />
                  </label>
                  <label className="flex min-h-11 items-center gap-3">
                    <input type="checkbox" name="release" />
                    {t("release")}
                  </label>
                  <PendingButton pending={grade.isPending} pendingAction="grading" type="submit">
                    {t("grade")}
                  </PendingButton>
                </form>
              )}
            </li>
          ))}
        </ul>
      )}
      {grade.isError && <p role="alert">{t("requestError")}</p>}
      {grade.isSuccess && <p role="status">{t("saved")}</p>}
    </details>
  )
}
