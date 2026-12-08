import { createContext, useContext, useId, useLayoutEffect, useRef, type PropsWithChildren, type ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { Button } from "@workspace/ui/components/button"
import { Field, FieldLabel } from "@workspace/ui/components/field"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { cn } from "cn"

const defaultPageSizes = [10, 20, 50, 100]
const FilterLayoutContext = createContext({ titleId: "", cards: false })

export function FilterLayout({ presentation, children }: PropsWithChildren<{
  presentation?: "list" | "cards"
}>) {
  const titleId = useId()
  return (
    <FilterLayoutContext.Provider value={{ titleId, cards: presentation === "cards" }}>
      <section aria-labelledby={titleId} className="flex min-w-0 flex-col gap-3 sm:gap-4">
        {children}
      </section>
    </FilterLayoutContext.Provider>
  )
}

export function FilterHeading({ title, description, headingAs: Heading = "h1", headingVisuallyHidden, children }: PropsWithChildren<{
  title: string
  description?: string
  headingAs?: "h1" | "h2"
  headingVisuallyHidden?: boolean
}>) {
  const { titleId } = useContext(FilterLayoutContext)
  return (
    <header className={cn("flex flex-wrap items-start justify-between gap-3", headingVisuallyHidden && (children ? "justify-end" : "sr-only"))}>
      <div className="min-w-0">
        <Heading id={titleId} className={cn("font-bold tracking-tight", Heading === "h1" ? "text-3xl sm:text-[2rem]" : "text-xl", headingVisuallyHidden && "sr-only")}>{title}</Heading>
        {description && <p className="mt-1 text-sm text-muted-foreground">{description}</p>}
      </div>
      {children}
    </header>
  )
}

export function FilterPanel({ children }: PropsWithChildren) {
  const { cards } = useContext(FilterLayoutContext)
  return (
    <div className={cn("flex min-w-0 flex-col", cards ? "gap-3" : "overflow-hidden rounded-xl border bg-card")}>
      {children}
    </div>
  )
}

export function FilterResults({ filterKey, limit, page, loading, children }: PropsWithChildren<{
  filterKey: string
  limit: number
  page: number
  loading: boolean
}>) {
  const { titleId, cards } = useContext(FilterLayoutContext)
  const viewport = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    if (viewport.current) viewport.current.scrollTop = 0
  }, [filterKey, limit, page])

  return (
    <div
      ref={viewport}
      role="region"
      aria-labelledby={titleId}
      aria-busy={loading}
      tabIndex={0}
      className={cn("overflow-auto focus-visible:outline-ring", cards ? "max-h-[65svh]" : "max-h-[60svh] min-h-36")}
    >
      {children}
    </div>
  )
}

export function FilterPagination({ limit, pageSizes, page, totalPages, loading, onLimitChange, hasPrevious, hasNext, previous, next, children }: {
  limit: number
  pageSizes?: readonly number[]
  totalPages?: number
  page: number
  loading: boolean
  onLimitChange: (limit: number) => void
  hasPrevious: boolean
  hasNext: boolean
  previous: () => void
  next: () => void
  children?: ReactNode
}) {
  const { t } = useTranslation()
  const { cards } = useContext(FilterLayoutContext)
  const sizeId = useId()
  return (
    <footer className={cn("flex flex-wrap items-center justify-between gap-3 py-3", cards ? "border-t" : "border-t bg-muted/35 px-4")}>
      <Field orientation="horizontal" className="w-auto">
        <FieldLabel htmlFor={sizeId}>{t("rowsPerPage")}</FieldLabel>
        <NativeSelect id={sizeId} value={limit} onChange={(event) => onLimitChange(Number(event.target.value))}>
          {(pageSizes ?? defaultPageSizes).map(size => <NativeSelectOption key={size} value={size}>{size}</NativeSelectOption>)}
        </NativeSelect>
      </Field>
      <nav aria-label={t("pagination")} className="flex flex-wrap items-center gap-2">
        {children}
        <Button variant="outline" size="sm" onClick={previous} disabled={!hasPrevious}>{t("previousPage")}</Button>
        <span role="status" className="px-1 text-sm tabular-nums">{totalPages === undefined ? t("pageNumber", { page }) : t("pageNumberWithTotal", { page, total: totalPages })}</span>
        <Button variant="outline" size="sm" onClick={next} disabled={!hasNext || loading}>{t("nextPage")}</Button>
      </nav>
    </footer>
  )
}
