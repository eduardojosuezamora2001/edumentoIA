import { toast } from "sonner"
import { Suspense, type ReactNode } from "react"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { SidebarInset, SidebarProvider, SidebarTrigger } from "@workspace/ui/components/sidebar"
import { TooltipProvider } from "@workspace/ui/components/tooltip"
import { AppSidebar } from "../components/AppSidebar"
import { useAuth } from "../features/auth/provider"
import { browserAuth } from "../services/auth"
import { api } from "../services/http"
import { Failure } from "../components/RequestFeedback"
import { PageLoading } from "../components/PageLoading"

function ProfileRegistration() {
  const { session } = useAuth()
  const profile = useQuery({ queryKey: ["profile", session?.user.id], queryFn: () => api("/profiles/me", session!.user.id, z.object({ id: z.guid(), email: z.string().nullable() }), { method: "POST" }) })
  return profile.isLoadingError ? <Failure error={profile.error}/> : null
}

export function WorkspaceLayout({ familyOnly, children, loading = <PageLoading /> }: {
  familyOnly: boolean
  children: ReactNode
  loading?: ReactNode
}) {
  const { t } = useTranslation()
  const { session } = useAuth()
  if (!session) return null

  return (
    <TooltipProvider>
      <SidebarProvider>
        <a href="#workspace-content" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-card focus:p-2">{t("skipToContent")}</a>
        <AppSidebar familyOnly={familyOnly} userId={session.user.id} email={session.user.email} onSignOut={() => {
          void browserAuth.signOut().then(result => { if (result.error) toast.error(t("requestError")) })
        }} />
        <SidebarInset className="min-w-0">
          <header className="flex min-h-16 shrink-0 items-center justify-between gap-2 border-b px-4 sm:px-7 lg:px-10">
            <div className="flex min-w-0 items-center gap-2">
              <SidebarTrigger aria-label={t("toggleSidebar")} />
              <span className="truncate text-sm font-medium">{t("workspace")}</span>
            </div>
          </header>
          <div id="workspace-content" tabIndex={-1} className="mx-auto flex w-full min-w-0 max-w-[82rem] flex-1 flex-col gap-5 px-4 py-6 sm:px-7 lg:gap-6 lg:px-10 lg:py-8">
            <ProfileRegistration />
            <Suspense fallback={loading}>{children}</Suspense>
          </div>
        </SidebarInset>
      </SidebarProvider>
    </TooltipProvider>
  )
}
