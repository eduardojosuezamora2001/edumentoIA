import { useQuery } from "@tanstack/react-query"
import { Link } from "react-router-dom"
import { useTranslation } from "react-i18next"
import { ArrowRight01Icon, BankIcon, Building03Icon } from "@hugeicons/core-free-icons"
import { HugeiconsIcon } from "@hugeicons/react"
import { useAuth } from "../auth/provider"
import { contextOptions } from "./directory"

export function ContextScopes() {
  const { t } = useTranslation()
  const { session } = useAuth()
  const query = useQuery({ ...contextOptions(session?.user.id ?? ""), enabled: !!session })

  if (query.isPending) return <p role="status">{t("loading")}</p>
  if (query.isError) return <p role="alert">{t("requestError")}</p>
  if (!query.data.organizations.length && !query.data.institutions.length) {
    return <p role="status">{t("noMemberships")}</p>
  }
  const categories = [
    { label: t("organizations"), path: "/organizations", items: query.data.organizations, icon: BankIcon },
    { label: t("institutions"), path: "/institutions", items: query.data.institutions, icon: Building03Icon },
  ].filter(category => category.items.length)
  return <div className="grid gap-5 sm:grid-cols-2">
    {categories.map(category => <section aria-label={category.label} className="min-w-0" key={category.path}>
      <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold text-muted-foreground">
        <HugeiconsIcon icon={category.icon} className="size-4" aria-hidden="true" />
        {category.label}
      </h3>
      <ul className="divide-y overflow-hidden rounded-lg border">
        {category.items.map(item => <li key={item.id}>
          <Link className="flex min-h-11 items-center justify-between gap-3 rounded-md px-3 py-2 font-medium hover:bg-muted focus-visible:outline-offset-[-2px]" to={`${category.path}/${item.id}`}>
            <span className="wrap-anywhere">{item.name}</span>
            <HugeiconsIcon icon={ArrowRight01Icon} className="size-4 shrink-0 text-primary" aria-hidden="true" />
          </Link>
        </li>)}
      </ul>
    </section>)}
  </div>
}
