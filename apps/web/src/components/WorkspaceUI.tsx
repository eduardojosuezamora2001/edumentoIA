import { useState, type ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import {
  Dialog, DialogClose, DialogContent, DialogDescription, DialogHeader,
  DialogTitle, DialogTrigger,
} from "@workspace/ui/components/dialog"
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent,
  AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@workspace/ui/components/alert-dialog"

export function PageHeading({ title, description, action, context }: {
  title: ReactNode
  description?: ReactNode
  action?: ReactNode
  context?: ReactNode
}) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4 border-b pb-4 sm:pb-5">
      <div className="min-w-0">
        {context && <p className="mb-1 text-sm font-semibold text-primary">{context}</p>}
        <h1 className="text-3xl font-bold tracking-tight sm:text-[2rem]">{title}</h1>
        {description && <p className="mt-1 max-w-prose text-sm leading-relaxed text-muted-foreground">{description}</p>}
      </div>
      {action}
    </header>
  )
}

export function FormDialog({ open, onOpenChange, title, description, trigger, triggerVariant, pending, wide, children }: {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
  description?: string
  trigger?: string
  triggerVariant?: "success" | "destructive"
  pending?: boolean
  wide?: boolean
  children: ReactNode
}) {
  const { t } = useTranslation()
  return (
    <Dialog open={open} onOpenChange={(next) => {
      if (next || !pending) onOpenChange(next)
    }}>
      {trigger && <DialogTrigger render={<Button type="button" variant={triggerVariant} />}>{trigger}</DialogTrigger>}
      <DialogContent showCloseButton={false} className={`max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] overflow-y-auto sm:p-6 ${wide ? "sm:max-w-2xl lg:max-w-5xl" : "sm:max-w-2xl"}`}>
        <DialogHeader className="flex flex-row items-start justify-between gap-3 text-left">
          <div className="grid min-w-0 gap-2">
            <DialogTitle className="text-xl leading-tight">{title}</DialogTitle>
            {description && <DialogDescription>{description}</DialogDescription>}
          </div>
          <DialogClose render={<Button type="button" variant="ghost" disabled={pending} />}>{t("dialogClose")}</DialogClose>
        </DialogHeader>
        {children}
      </DialogContent>
    </Dialog>
  )
}

type ConfirmationLabels = { cancel: string; confirm: string }
type Confirmation = { message: string; action: () => void; tone: boolean | "success"; labels?: ConfirmationLabels }

export function useActionConfirmation() {
  const { t } = useTranslation()
  const [pending, setPending] = useState<Confirmation | null>(null)

  const dialog = (
    <AlertDialog open={pending !== null} onOpenChange={(open) => { if (!open) setPending(null) }}>
      <AlertDialogContent className="w-[calc(100%-2rem)]">
        <AlertDialogHeader>
          <AlertDialogTitle>{t("actionConfirmation")}</AlertDialogTitle>
          <AlertDialogDescription>{pending?.message}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>{pending?.labels?.cancel ?? t("actionCancel")}</AlertDialogCancel>
          <AlertDialogAction type="button" variant={pending?.tone === "success" ? "success" : pending?.tone ? "destructive" : "default"} onClick={() => {
            const action = pending?.action
            setPending(null)
            action?.()
          }}>{pending?.labels?.confirm ?? t("actionConfirm")}</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
  return {
    ask: (message: string, action: () => void, tone: boolean | "success" = false, labels?: ConfirmationLabels) => setPending({ message, action, tone, labels }),
    dialog,
  }
}
