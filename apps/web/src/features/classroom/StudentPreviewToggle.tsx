import { StudentIcon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"
import { Button } from "@workspace/ui/components/button"
import { useTranslation } from "react-i18next"

export function StudentPreviewToggle({ active, onToggle }: {
  active: boolean
  onToggle: () => void
}) {
  const { t } = useTranslation("classroom")

  return (
    <Button
      type="button"
      role="switch"
      aria-checked={active}
      variant={active ? "secondary" : "outline"}
      className="min-h-10"
      onClick={onToggle}
    >
      <HugeiconsIcon icon={StudentIcon} data-icon="inline-start" aria-hidden="true" />
      {t("studentPreview")}
      <span aria-hidden="true" className={active ? "size-2 rounded-full bg-success" : "size-2 rounded-full border border-current"} />
    </Button>
  )
}
