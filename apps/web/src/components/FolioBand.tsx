import type { ReactNode } from "react"
import { cn } from "cn"

const tones = {
  jade: "bg-folio-jade text-folio-jade-ink",
  clay: "bg-folio-clay text-folio-clay-ink",
  blue: "bg-folio-blue text-folio-blue-ink",
}

export function FolioBand({ tone = "jade", children }: {
  tone?: keyof typeof tones
  children: ReactNode
}) {
  return <span className={cn("folio-band flex min-h-15 items-center wrap-anywhere px-4 py-3 text-sm font-semibold tabular-nums", tones[tone])}>
    {children}
  </span>
}
