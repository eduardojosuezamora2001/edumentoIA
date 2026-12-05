import { PendingButton } from "../../components/PendingButton"
import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { z } from "zod"
import { api } from "../../services/http"
import {
  answerSchema,
  input,
  openSource,
  panel,
  root,
  send,
  type Answer,
} from "../../services/curriculum"

export function AnswerView({
  answer,
  institution,
  token,
}: {
  answer: Answer
  institution: string
  token: string
}) {
  const { t } = useTranslation("curriculum")
  const [error, setError] = useState(false)
  return (
    <article className="flex flex-col gap-3">
      <p className="text-sm text-muted-foreground">{t("aiSuggestion")}</p>
      <p className="whitespace-pre-wrap">
        {answer.supported ? answer.answer : t("noEvidence")}
      </p>
      {answer.citations.map((citation, index) => (
        <blockquote
          key={citation.chunk_id + index}
          className="border-l-2 border-border pl-4"
        >
          <p className="whitespace-pre-wrap">{citation.quote}</p>
          {citation.document_title && (
            <p className="text-sm text-muted-foreground">
              {citation.document_title} · v{citation.version_number}
            </p>
          )}
          <Button
            type="button"
            variant="outline"
            onClick={() =>
              void openSource(
                institution,
                token,
                citation.version_id,
                citation.page
              ).catch(() => setError(true))
            }
          >
            {t("page", { count: citation.page })} ·{" "}
            {citation.section || citation.version_id.slice(0, 8)}
          </Button>
        </blockquote>
      ))}
      {error && <p role="alert">{t("requestError")}</p>}
    </article>
  )
}

export function Assistant({
  institution,
  token,
  selected,
  aiReady,
}: {
  institution: string
  token: string
  selected: string[]
  aiReady: boolean
}) {
  const { t } = useTranslation("curriculum")
  const cache = useQueryClient()
  const [conversation, setConversation] = useState<string>()
  const history = useQuery({
    queryKey: ["rag-history", institution, conversation],
    enabled: !!conversation,
    queryFn: () =>
      api(
        `${root(institution)}/conversations/${conversation}`,
        token,
        z.array(
          z.object({ id: z.guid(), prompt: z.string(), response: answerSchema })
        )
      ),
  })
  const conversations = useQuery({
    queryKey: ["rag-conversations", institution],
    queryFn: () =>
      api(
        `${root(institution)}/conversations`,
        token,
        z.array(z.object({ id: z.guid(), created_at: z.string() }))
      ),
  })
  const ask = useMutation({
    mutationFn: (prompt: string) =>
      send(`${root(institution)}/chat`, token, answerSchema, {
        prompt,
        version_ids: selected,
        conversation_id: conversation ?? null,
      }),
    onSuccess: async (answer) => {
      setConversation(answer.conversation_id)
      await cache.invalidateQueries({ queryKey: ["rag-history", institution] })
      await cache.invalidateQueries({
        queryKey: ["rag-conversations", institution],
      })
    },
  })
  return (
    <section className={panel}>
      <h2 className="text-lg font-medium">{t("assistant")}</h2>
      <p className="text-sm text-muted-foreground">
        {t("selectedSources", { count: selected.length })}
      </p>
      {!aiReady && <p role="status">{t("aiUnavailable")}</p>}
      <label>
        {t("conversations")}
        <select
          className={input}
          value={conversation ?? ""}
          onChange={(event) => setConversation(event.target.value || undefined)}
        >
          <option value="">{t("newConversation")}</option>
          {conversations.data?.map((item) => (
            <option key={item.id} value={item.id}>
              {new Date(item.created_at).toLocaleString()}
            </option>
          ))}
        </select>
      </label>
      {history.data?.map((message) => (
        <section
          key={message.id}
          className="flex flex-col gap-3 border-b border-border py-4"
        >
          <p className="font-medium">{message.prompt}</p>
          <AnswerView
            answer={message.response}
            institution={institution}
            token={token}
          />
        </section>
      ))}
      <form
        className="flex flex-col gap-3"
        onSubmit={(event) => {
          event.preventDefault()
          const data = new FormData(event.currentTarget)
          ask.mutate(String(data.get("prompt")))
        }}
      >
        <label>
          {t("question")}
          <textarea
            name="prompt"
            className={input}
            minLength={3}
            maxLength={2000}
            required
          />
        </label>
        <PendingButton pending={ask.isPending}
          type="submit"
          disabled={!aiReady || !selected.length || ask.isPending}
        >
          {ask.isPending ? t("thinking") : t("ask")}
        </PendingButton>
      </form>
      {ask.isPending && <p role="status">{t("thinking")}</p>}
      {(ask.isError || history.isError || conversations.isError) && (
        <p role="alert">{t("requestError")}</p>
      )}
    </section>
  )
}
