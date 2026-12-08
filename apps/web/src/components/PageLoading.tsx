import { useTranslation } from "react-i18next"

export function PageLoading() {
  const { t } = useTranslation()

  return (
    <div
      role="status"
      className="flex min-h-48 flex-1 flex-col items-center justify-center gap-3 p-6"
    >
      <img
        src="/loading/buho-leyendo.gif"
        alt=""
        fetchPriority="low"
        className="h-32 w-32 object-contain sm:h-40 sm:w-40"
      />
      <span className="inline-flex items-center gap-2 rounded-full bg-primary/10 px-3 py-1.5 text-sm font-medium text-foreground">
        <span aria-hidden="true" className="size-4 shrink-0 rounded-full border-2 border-primary/30 border-t-primary motion-safe:animate-spin" />
        {t("loading")}
      </span>
    </div>
  )
}
