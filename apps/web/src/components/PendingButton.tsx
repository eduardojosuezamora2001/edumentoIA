import type { ComponentProps } from "react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"

export type PendingAction = "processing" | "saving" | "sending" | "publishing" | "checking" | "signingIn" | "confirmingTransfer" | "grading"

export function PendingButton({ pending, pendingAction = "processing", disabled, children, ...props }: ComponentProps<typeof Button> & {
  pending: boolean
  pendingAction?: PendingAction
}) {
  const { t } = useTranslation()
  return <Button {...props} disabled={disabled || pending} aria-busy={pending || undefined}>
    {pending ? <>
      <span aria-hidden="true" className="size-3.5 shrink-0 rounded-full border-2 border-current border-r-transparent motion-safe:animate-spin" />
      {t(`pendingActions.${pendingAction}`)}
    </> : children}
  </Button>
}
