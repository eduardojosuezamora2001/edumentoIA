import { useId, useLayoutEffect, useRef, type ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Field, FieldLabel } from "@workspace/ui/components/field"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { cn } from "cn"

type Props = {
  title: string
  headingAs?: "h1" | "h2"
  headingVisuallyHidden?: boolean
  presentation?: "list" | "cards"
  description?: string
  actions?: ReactNode
  paginationAction?: ReactNode
  filters: ReactNode
  limit: number
  pageSizes?: readonly number[]
  filterKey: string
  onLimitChange: (limit: number) => void
  results: ReactNode
  page: number
  hasPrevious: boolean
  hasNext: boolean
  previous: () => void
  next: () => void
  loading: boolean
}

export function FilterLayout(props: Props) {
  const { t } = useTranslation()
  const titleId = useId()
  const sizeId = useId()
  const viewport = useRef<HTMLDivElement>(null)
  const { filterKey, limit, page, headingAs: Heading = "h1" } = props
  const cards = props.presentation === "cards"
  useLayoutEffect(() => {
    if (viewport.current) viewport.current.scrollTop = 0
  }, [filterKey, limit, page])

  return (
    <section aria-labelledby={titleId} className="flex min-w-0 flex-col gap-3 sm:gap-4">
      <header className={cn("flex flex-wrap items-start justify-between gap-3", props.headingVisuallyHidden && (props.actions ? "justify-end" : "sr-only"))}>
        <div className="min-w-0">
          <Heading id={titleId} className={cn("font-bold tracking-tight", Heading === "h1" ? "text-3xl sm:text-[2rem]" : "text-xl", props.headingVisuallyHidden && "sr-only")}>{props.title}</Heading>
          {props.description && <p className="mt-1 text-sm text-muted-foreground">{props.description}</p>}
        </div>
        {props.actions}
      </header>
      {props.filters}
      <div className={cn("flex min-w-0 flex-col", cards ? "gap-3" : "overflow-hidden rounded-xl border bg-card")}>
        <div
          ref={viewport}
          role="region"
          aria-labelledby={titleId}
          aria-busy={props.loading}
          tabIndex={0}
          className={cn("overflow-auto focus-visible:outline-ring", cards ? "max-h-[65svh]" : "max-h-[60svh] min-h-36")}
        >
          {props.results}
        </div>
        <footer className={cn("flex flex-wrap items-center justify-between gap-3 py-3", cards ? "border-t" : "border-t bg-muted/35 px-4")}>
          <Field orientation="horizontal" className="w-auto">
            <FieldLabel htmlFor={sizeId}>{t("rowsPerPage")}</FieldLabel>
            <NativeSelect id={sizeId} value={limit} onChange={(event) => props.onLimitChange(Number(event.target.value))}>
              {(props.pageSizes ?? [10, 20, 50, 100]).map(size => <NativeSelectOption key={size} value={size}>{size}</NativeSelectOption>)}
            </NativeSelect>
          </Field>
          <nav aria-label={t("pagination")} className="flex flex-wrap items-center gap-2">
            {props.paginationAction}
            <Button variant="outline" size="sm" onClick={props.previous} disabled={!props.hasPrevious}>{t("previousPage")}</Button>
            <span role="status" className="px-1 text-sm tabular-nums">{t("pageNumber", { page: props.page })}</span>
            <Button variant="outline" size="sm" onClick={props.next} disabled={!props.hasNext || props.loading}>{t("nextPage")}</Button>
          </nav>
        </footer>
      </div>
    </section>
  )
}
