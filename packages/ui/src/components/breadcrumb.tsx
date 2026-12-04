import type { ComponentProps } from "react"
import { ArrowRight01Icon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"

export function Breadcrumb(props: ComponentProps<"nav">) {
  return <nav data-slot="breadcrumb" {...props} />
}

export function BreadcrumbList(props: ComponentProps<"ol">) {
  return <ol className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground" {...props} />
}

export function BreadcrumbItem(props: ComponentProps<"li">) {
  return <li className="min-w-0 wrap-break-word" {...props} />
}

export function BreadcrumbSeparator() {
  return <li role="presentation" aria-hidden="true"><HugeiconsIcon icon={ArrowRight01Icon} className="size-3.5" /></li>
}

export function BreadcrumbPage(props: ComponentProps<"span">) {
  return <span aria-current="page" className="text-foreground" {...props} />
}
