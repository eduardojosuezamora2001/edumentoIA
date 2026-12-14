import { ArrowRight01Icon, BookOpen01Icon, Building03Icon, DashboardSquare01Icon, BankIcon, Logout01Icon, Mail01Icon, Settings01Icon, Shield01Icon, StudentIcon, UserIcon, WorkflowSquare01Icon } from "@hugeicons/core-free-icons"
import { DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuTrigger } from "@workspace/ui/components/dropdown-menu"
import { HugeiconsIcon } from "@hugeicons/react"
import { useQueries, useQuery } from "@tanstack/react-query"
import { useState, type ComponentProps, type ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { Link, NavLink, matchPath, useLocation } from "react-router-dom"
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@workspace/ui/components/collapsible"
import {
  Sidebar, SidebarContent, SidebarFooter, SidebarGroup, SidebarGroupContent,
  SidebarGroupLabel, SidebarHeader, SidebarMenu, SidebarMenuButton, SidebarMenuItem,
  SidebarMenuSub, SidebarMenuSubButton, SidebarMenuSubItem,
  SidebarRail, useSidebar,
} from "@workspace/ui/components/sidebar"
import { contextOptions, directoryPresenceOptions, platformCapabilitiesOptions, studentRecordAccessOptions, useManagedInstitutions } from "../features/institutional/directory"
import { BrandMark } from "./BrandMark"
import { AccountAvatar, profileCardOptions } from "../features/auth/AccountProfile"

function SidebarSection({ label, icon, active, children }: {
  label: string
  icon: ComponentProps<typeof HugeiconsIcon>["icon"]
  active: boolean
  children: ReactNode
}) {
  const { isMobile, state, setOpen } = useSidebar()
  const [expanded, setExpanded] = useState<boolean>()
  const iconOnly = !isMobile && state === "collapsed"

  return (
    <Collapsible render={<SidebarMenuItem />} open={!iconOnly && (expanded ?? active)}
      onOpenChange={next => {
        if (iconOnly) setOpen(true)
        setExpanded(next)
      }}>
      <CollapsibleTrigger render={<SidebarMenuButton isActive={active} tooltip={label} />}
        aria-label={label} className="group/section-trigger">
        <HugeiconsIcon icon={icon} aria-hidden="true" />
        <span className="truncate">{label}</span>
        <HugeiconsIcon icon={ArrowRight01Icon} aria-hidden="true"
          className="ml-auto motion-safe:transition-transform group-aria-expanded/section-trigger:rotate-90" />
      </CollapsibleTrigger>
      <CollapsibleContent render={<SidebarMenuSub />}>{children}</CollapsibleContent>
    </Collapsible>
  )
}

export function AppSidebar({ userId, email, familyOnly, onSignOut }: { userId: string; email: string | null; familyOnly: boolean; onSignOut: () => void }) {
  const { t } = useTranslation()
  const { pathname, search } = useLocation()
  const { setOpenMobile } = useSidebar()
  const context = useQuery(contextOptions(userId))
  const account = useQuery(profileCardOptions(userId))
  const accountName = account.data?.name || email || t("accountMenu")
  const institutions = useQuery({ ...directoryPresenceOptions(userId), enabled: !familyOnly })
  const activeInstitutions = context.data?.institutions.filter(item => item.status === "active") ?? []
  const recordCandidates = activeInstitutions.filter(item => !item.guardian_only)
  const records = useQueries({
    queries: recordCandidates.map(item => studentRecordAccessOptions(item.id, userId)),
  })
  const studentInstitutions = recordCandidates.filter((_, index) => records[index]?.isSuccess)
  const { managed: managedInstitutions } = useManagedInstitutions(activeInstitutions, userId)
  const admin = useQuery(platformCapabilitiesOptions(userId))
  const familyInstitutions = activeInstitutions.filter(item => item.has_guardian_role)
  const organizations = context.data?.organizations ?? []
  const catalogOrganizations = organizations.filter(item => item.can_manage_catalog)
  const assessmentOrganizations = organizations.filter(item => item.organization_type === "MEP" && item.can_manage_catalog)
  const oversightOrganizations = organizations.filter(item => item.can_read_academic_directory)
  const teacherRegistrationOrganizations = organizations.filter(item => item.can_register_teachers)
  const isOversightPath = !!matchPath("/organizations/:organizationId/academic-oversight/*", pathname)
  const organizationId = matchPath("/organizations/:organizationId/*", pathname)?.params.organizationId
  const selectedOrganization = organizations.find(item => item.id === organizationId)
  const institutionId = matchPath("/institutions/:institutionId/*", pathname)?.params.institutionId
  const namedInstitution = activeInstitutions.find(item => item.id === institutionId)
    ?? (!institutionId && !organizationId && activeInstitutions.length === 1 ? activeInstitutions[0] : undefined)
  const isCatalogPath = !!matchPath("/organizations/:organizationId/academic-catalog", pathname)
  const isAssessmentGuidelinePath = !!matchPath("/organizations/:organizationId/academic-guidelines/exam", pathname)
  const isTeacherRegistrationPath = !!matchPath("/organizations/:organizationId/temporary-teachers", pathname)
  const closeMobile = () => setOpenMobile(false)

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="px-3 pt-4 group-data-[collapsible=icon]:px-2">
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" render={<Link to="/" onClick={closeMobile} />} aria-label="EduMentor AI" tooltip="EduMentor AI">
              <BrandMark className="text-xl" />
              <span className="truncate text-lg font-extrabold tracking-tight">EduMentor <small className="text-primary">AI</small></span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
        {namedInstitution && <div className="mt-1 grid gap-0.5 border-y px-2 py-3 group-data-[collapsible=icon]:hidden">
          <span className="truncate text-sm font-semibold" title={namedInstitution.name}>{namedInstitution.name}</span>
          <span className="text-xs text-muted-foreground">{t("institution")}</span>
        </div>}
      </SidebarHeader>
      <SidebarContent role="navigation" aria-label={t("navigation")}>
        {familyInstitutions.length > 0 && <SidebarGroup>
          <SidebarGroupLabel>{t("students:familyWorkspace")}</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {familyInstitutions.flatMap(institution => {
                const base = `/institutions/${institution.id}/guardians`
                const suffix = familyInstitutions.length > 1 ? ` · ${institution.name}` : ""
                return [
                  { to: base, label: t("students:familyStudents") + suffix, icon: StudentIcon },
                  { to: base + "/transfers", label: t("students:transfers") + suffix, icon: Mail01Icon },
                ].map(item => <SidebarMenuItem key={item.to}>
                  <SidebarMenuButton render={<NavLink to={item.to} end onClick={closeMobile} />}
                    isActive={pathname === item.to} tooltip={item.label}>
                    <HugeiconsIcon icon={item.icon} aria-hidden="true" />
                    <span className="truncate">{item.label}</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>)
              })}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>}
        {!familyOnly && <>
        <SidebarGroup>
          <SidebarGroupLabel>{t("navigation")}</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              <SidebarMenuItem>
                <SidebarMenuButton render={<NavLink to="/" end onClick={closeMobile} />} isActive={pathname === "/"} aria-label={t("overview")} tooltip={t("overview")}>
                  <HugeiconsIcon icon={DashboardSquare01Icon} aria-hidden="true" />
                  <span>{t("overview")}</span>
                </SidebarMenuButton>
              </SidebarMenuItem>
              <SidebarMenuItem>
                <SidebarMenuButton render={<NavLink to="/requests" onClick={closeMobile} />} isActive={pathname === "/requests"} aria-label={t("requests")} tooltip={t("requests")}>
                  <HugeiconsIcon icon={Mail01Icon} aria-hidden="true" />
                  <span>{t("requests")}</span>
                </SidebarMenuButton>
              </SidebarMenuItem>
              {admin.data?.can_verify_organizations ? (
                <SidebarMenuItem>
                  <SidebarMenuButton render={<NavLink to="/admin" onClick={closeMobile} />} isActive={pathname === "/admin"} aria-label={t("adminTitle")} tooltip={t("adminTitle")}>
                    <HugeiconsIcon icon={Shield01Icon} aria-hidden="true" />
                    <span>{t("adminTitle")}</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ) : null}
              {oversightOrganizations.length === 0 && <SidebarMenuItem>
                <SidebarMenuButton render={<NavLink to="/classrooms" end onClick={closeMobile} />}
                  isActive={!!matchPath("/classrooms", pathname) || !!matchPath("/institutions/:institutionId/classrooms/*", pathname)}
                  aria-label={t("academic:classroomsTab")} tooltip={t("academic:classroomsTab")}>
                  <HugeiconsIcon icon={BookOpen01Icon} aria-hidden="true" />
                  <span>{t("academic:classroomsTab")}</span>
                </SidebarMenuButton>
              </SidebarMenuItem>}
              {studentInstitutions.map(item => {
                const path = `/institutions/${item.id}/my-record`
                const label = t("students:myAcademicRecord") +
                  (studentInstitutions.length > 1 ? ` · ${item.name}` : "")
                return <SidebarMenuItem key={item.id}>
                  <SidebarMenuButton render={<NavLink to={path} end onClick={closeMobile} />}
                    isActive={pathname === path} tooltip={label} aria-label={label}>
                    <HugeiconsIcon icon={StudentIcon} aria-hidden="true" />
                    <span className="truncate">{label}</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              })}
              {activeInstitutions.some(item => item.has_teacher_role) && <SidebarMenuItem>
                <SidebarMenuButton render={<NavLink to="/teacher-library" onClick={closeMobile} />}
                  isActive={pathname === "/teacher-library"} tooltip={t("classroom:teacherLibrary")}>
                  <HugeiconsIcon icon={BookOpen01Icon} aria-hidden="true" />
                  <span>{t("classroom:teacherLibrary")}</span>
                </SidebarMenuButton>
              </SidebarMenuItem>}
              {managedInstitutions.length > 0 && <>
                <SidebarSection label={t("students:studentsNavigation")} icon={StudentIcon}
                  active={managedInstitutions.some(item => pathname === `/institutions/${item.id}/students/search`)}>
                  {managedInstitutions.map(item => {
                    const path = `/institutions/${item.id}/students/search`
                    return <SidebarMenuSubItem key={item.id}>
                      <SidebarMenuSubButton render={<NavLink to={path} end onClick={closeMobile} />} isActive={pathname === path}>
                        <span>{t("students:studentSearch")}{managedInstitutions.length > 1 ? ` · ${item.name}` : ""}</span>
                      </SidebarMenuSubButton>
                    </SidebarMenuSubItem>
                  })}
                </SidebarSection>
                <SidebarSection label={t("students:processesNavigation")} icon={WorkflowSquare01Icon}
                  active={managedInstitutions.some(item => ["transfers", "enrollment"].some(page => pathname === `/institutions/${item.id}/students/${page}`))}>
                  {managedInstitutions.flatMap(item => (["transfers", "enrollment"] as const).map(page => {
                    const path = `/institutions/${item.id}/students/${page}`
                    return <SidebarMenuSubItem key={path}>
                      <SidebarMenuSubButton render={<NavLink to={path} end onClick={closeMobile} />} isActive={pathname === path}>
                        <span>{t(page === "transfers" ? "students:transfers" : "students:inPersonEnrollment")}{managedInstitutions.length > 1 ? ` · ${item.name}` : ""}</span>
                      </SidebarMenuSubButton>
                    </SidebarMenuSubItem>
                  }))}
                </SidebarSection>
              </>}
              {oversightOrganizations.length > 0 && (
                <SidebarSection label={t("oversightNav")} icon={Shield01Icon} active={isOversightPath}>
                  {oversightOrganizations.flatMap(org => {
                    const path = `/organizations/${org.id}/academic-oversight`
                    const requestedSection = new URLSearchParams(search).get("section")
                    const activeSection = requestedSection === "teachers" ? "employees" : requestedSection ?? "centers"
                    return (["students", "employees", "centers"] as const).map(section => (
                      <SidebarMenuSubItem key={org.id + section}>
                        <SidebarMenuSubButton render={<NavLink to={path + "?section=" + section} onClick={closeMobile} />}
                          isActive={pathname === path && activeSection === section}>
                          <span>{t(`oversightSection.${section}`)}{oversightOrganizations.length > 1 ? ` · ${org.name}` : ""}</span>
                        </SidebarMenuSubButton>
                      </SidebarMenuSubItem>
                    ))
                  })}
                </SidebarSection>
              )}
              {teacherRegistrationOrganizations.length > 0 && (
                <SidebarSection label={t("temporaryTeachers.navigation")} icon={UserIcon} active={isTeacherRegistrationPath}>
                  {teacherRegistrationOrganizations.map(org => {
                    const path = `/organizations/${org.id}/temporary-teachers`
                    return <SidebarMenuSubItem key={org.id}>
                      <SidebarMenuSubButton render={<NavLink to={path} end onClick={closeMobile} />} isActive={pathname === path}>
                        <span>{t("temporaryTeachers.navigation")}{teacherRegistrationOrganizations.length > 1 ? ` · ${org.name}` : ""}</span>
                      </SidebarMenuSubButton>
                    </SidebarMenuSubItem>
                  })}
                </SidebarSection>
              )}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
        {organizations.length > 0 ? (
          <SidebarGroup>
            {selectedOrganization && <SidebarGroupLabel className="truncate">{selectedOrganization.name}</SidebarGroupLabel>}
            <SidebarGroupContent>
              <SidebarMenu>
                <SidebarSection label={t("organizations")} icon={BankIcon} active={!!selectedOrganization && !isCatalogPath && !isAssessmentGuidelinePath}>
                  {organizations.map(org => (
                    <SidebarMenuSubItem key={org.id}>
                      <SidebarMenuSubButton render={<NavLink to={`/organizations/${org.id}`} end onClick={closeMobile} />}
                        isActive={organizationId === org.id && !isCatalogPath}>
                        <span>{org.name}</span>
                      </SidebarMenuSubButton>
                    </SidebarMenuSubItem>
                  ))}
                </SidebarSection>
                {catalogOrganizations.length > 0 && (
                  <SidebarSection label={t("academic:catalogsSidebar")} icon={BookOpen01Icon} active={isCatalogPath}>
                    {catalogOrganizations.map(org => {
                      const path = `/organizations/${org.id}/academic-catalog`
                      return <SidebarMenuSubItem key={org.id}>
                        <SidebarMenuSubButton render={<NavLink to={path} end onClick={closeMobile} />}
                          isActive={pathname === path} aria-label={t("academic:catalogSidebarFor", { organization: org.name })}>
                          <span>{org.name}</span>
                        </SidebarMenuSubButton>
                      </SidebarMenuSubItem>
                    })}
                  </SidebarSection>
                )}
                {assessmentOrganizations.length > 0 && (
                  <SidebarSection label={t("academic:assessmentNavigation")} icon={Shield01Icon} active={isAssessmentGuidelinePath}>
                    {assessmentOrganizations.map(org => {
                      const path = `/organizations/${org.id}/academic-guidelines/exam`
                      return <SidebarMenuSubItem key={org.id}>
                        <SidebarMenuSubButton render={<NavLink to={path} end onClick={closeMobile} />} isActive={pathname === path}>
                          <span>{t("academic:examGuidelineNavigation")}{assessmentOrganizations.length > 1 ? ` · ${org.name}` : ""}</span>
                        </SidebarMenuSubButton>
                      </SidebarMenuSubItem>
                    })}
                  </SidebarSection>
                )}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        ) : null}
        {oversightOrganizations.length === 0 && institutions.data ? (
          <SidebarGroup>
            <SidebarGroupContent>
              <SidebarMenu>
                <SidebarMenuItem>
                  <SidebarMenuButton render={<NavLink to="/institutions" onClick={closeMobile} />} isActive={!!matchPath("/institutions/*", pathname)} aria-label={t("institutions")} tooltip={t("institutions")}>
                    <HugeiconsIcon icon={Building03Icon} aria-hidden="true" />
                    <span>{t("institutions")}</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        ) : null}
        </>}
      </SidebarContent>
      <SidebarFooter className="border-t px-3 py-3 group-data-[collapsible=icon]:px-2">
        <SidebarMenu>
          <SidebarMenuItem>
            <DropdownMenu>
              <DropdownMenuTrigger render={<SidebarMenuButton size="lg" tooltip={t("accountMenu")} />} aria-label={t("accountMenu")}>
                <AccountAvatar user={userId} name={accountName} hasAvatar={account.data?.has_avatar ?? false} />
                <span className="grid min-w-0 flex-1 text-left group-data-[collapsible=icon]:hidden">
                  <span className="truncate font-medium">{accountName}</span>
                  {email && email !== accountName && <span className="truncate text-xs text-muted-foreground">{email}</span>}
                </span>
                <span aria-hidden="true" className="group-data-[collapsible=icon]:hidden">⋮</span>
              </DropdownMenuTrigger>
              <DropdownMenuContent side="right" align="end">
                <DropdownMenuGroup>
                  <DropdownMenuItem render={<Link to="/profile" onClick={closeMobile} />}>
                    <HugeiconsIcon icon={UserIcon} aria-hidden="true" />
                    {t("accountProfile.title")}
                  </DropdownMenuItem>
                  <DropdownMenuItem render={<Link to="/settings" onClick={closeMobile} />}>
                    <HugeiconsIcon icon={Settings01Icon} aria-hidden="true" />
                    {t("workspaceSettings")}
                  </DropdownMenuItem>
                  <DropdownMenuItem onClick={onSignOut}>
                    <HugeiconsIcon icon={Logout01Icon} aria-hidden="true" />
                    {t("signOut")}
                  </DropdownMenuItem>
                </DropdownMenuGroup>
              </DropdownMenuContent>
            </DropdownMenu>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}
