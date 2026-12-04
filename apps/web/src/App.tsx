import { Toaster, toast } from "sonner"
import { NavigationMenu, NavigationMenuContent, NavigationMenuItem, NavigationMenuLink, NavigationMenuList, NavigationMenuTrigger } from "@workspace/ui/components/navigation-menu"
import { Card, CardContent, CardHeader, CardTitle } from "@workspace/ui/components/card"
import { FormDialog, PageHeading } from "./components/WorkspaceUI"
import { lazy, Suspense, useState, type FormEvent, type ReactNode } from "react"
import { BrowserRouter, Link, Route, Routes, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom"
import { NuqsAdapter } from "nuqs/adapters/react-router/v7"
import { QueryClient, QueryClientProvider, useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Button } from "@workspace/ui/components/button"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { SidebarInset, SidebarProvider, SidebarTrigger } from "@workspace/ui/components/sidebar"
import { TooltipProvider } from "@workspace/ui/components/tooltip"
import { AppSidebar } from "./components/AppSidebar"
import { BrandMark } from "./components/BrandMark"
import { Field, FieldGroup, FieldLabel } from "@workspace/ui/components/field"
import { NativeSelect, NativeSelectOption } from "@workspace/ui/components/native-select"
import { InstitutionDirectoryPage } from "./features/institutional/InstitutionDirectoryPage"
import { MepOrganizationPage, RegionalDirectoratePage } from "./features/institutional/TerritorialPages"
import { TerritorialCenterActions } from "./features/institutional/TerritorialManagement"
import { DirectorTransferQueue } from "./features/institutional/DirectorTransferQueue"
import { useTheme } from "./components/theme-provider"
import { AuthProvider, useAuth } from "./features/auth/provider"
import { browserAuth } from "./features/auth/client"
import { api, ApiError, institutionInput, institutionSchema, requestSchema } from "./features/institutional/api"
import { OrganizationActions } from "./features/institutional/OrganizationActions"
import { StaffPanel } from "./features/institutional/StaffPanel"
import { InstitutionBreadcrumb, InstitutionOverview, useInstitutionDetail } from "./features/institutional/InstitutionOverview"
import { contextOptions, regionalDirectoryOptions, type TerritoryManagement } from "./features/institutional/directory"
import { ContextScopes } from "./features/institutional/ContextScopes"
import { ClassroomIndex } from "./features/classroom/ClassroomIndex"
import { AllClassroomsPage } from "./features/classroom/ClassroomDirectory"

const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 30_000 } } })
const InsightsPage = lazy(() => import("./features/insights/InsightsPage").then((module) => ({ default: module.InsightsPage })))
const AcademicPage = lazy(() => import("./features/academic/AcademicPage").then((module) => ({ default: module.AcademicPage })))
const ClassroomPage = lazy(() => import("./features/classroom/ClassroomPage").then((module) => ({ default: module.ClassroomPage })))
const AttemptPage = lazy(() => import("./features/classroom/AttemptPage").then((module) => ({ default: module.AttemptPage })))
const CurriculumPage = lazy(() => import("./features/curriculum/CurriculumPage").then((module) => ({ default: module.CurriculumPage })))
const StudentsPage = lazy(() => import("./features/students/StudentsPage").then((module) => ({ default: module.StudentsPage })))
const AdminPage = lazy(() => import("./features/institutional/AdminPage").then((module) => ({ default: module.AdminPage })))
const InstitutionCatalog = lazy(() => import("./features/academic/InstitutionCatalog").then((module) => ({ default: module.InstitutionCatalog })))
const AcademicOversight = lazy(() => import("./features/academic/AcademicOversight").then((module) => ({ default: module.AcademicOversight })))
const OrganizationCatalog = lazy(() => import("./features/academic/OrganizationCatalog").then((module) => ({ default: module.OrganizationCatalog })))
const CreateClassroomPage = lazy(() => import("./features/classroom/CreateClassroomPage").then((module) => ({ default: module.CreateClassroomPage })))
const AttendancePage = lazy(() => import("./features/attendance/AttendancePage").then((module) => ({ default: module.AttendancePage })))
const GuardianStudentsPage = lazy(() => import("./features/students/GuardianStudentsPage").then((module) => ({ default: module.GuardianStudentsPage })))
const GradebookPage = lazy(() => import("./features/gradebook/GradebookPage").then((module) => ({ default: module.GradebookPage })))
const MyAcademicRecordPage = lazy(() => import("./features/students/MyAcademicRecordPage").then((module) => ({ default: module.MyAcademicRecordPage })))
const inputClass = "w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
const panelClass = "rounded-lg border border-border bg-card p-5"

function Notice({ children, error = false }: { children: ReactNode; error?: boolean }) {
  return <p role={error ? "alert" : "status"} className={error ? "text-sm text-destructive" : "text-sm text-muted-foreground"}>{children}</p>
}
function Failure({ error }: { error: unknown }) {
  const { t } = useTranslation()
  if (!error) return null
  const key = error instanceof ApiError ? error.status === 403 ? "forbidden" : error.status === 401 ? "unauthorized" : "requestError" : "requestError"
  return <Notice error>{t(key)}</Notice>
}
function Preferences() {
  const { t, i18n } = useTranslation(); const { theme, setTheme } = useTheme()
  return <FieldGroup className="grid gap-4 sm:grid-cols-2">
    <Field>
      <FieldLabel htmlFor="workspace-language">{t("language")}</FieldLabel>
      <NativeSelect id="workspace-language" className="w-full" value={i18n.language} onChange={event => void i18n.changeLanguage(event.target.value)}>
        <NativeSelectOption value="es-CR" lang="es-CR">Español (Costa Rica)</NativeSelectOption>
        <NativeSelectOption value="en" lang="en">English</NativeSelectOption>
      </NativeSelect>
    </Field>
    <Field>
      <FieldLabel htmlFor="workspace-theme">{t("theme")}</FieldLabel>
      <NativeSelect id="workspace-theme" className="w-full" value={theme} onChange={event => setTheme(event.target.value as "light" | "dark" | "system")}>
        <NativeSelectOption value="light">{t("light")}</NativeSelectOption>
        <NativeSelectOption value="dark">{t("dark")}</NativeSelectOption>
        <NativeSelectOption value="system">{t("system")}</NativeSelectOption>
      </NativeSelect>
    </Field>
  </FieldGroup>
}
function SettingsPage() {
  const { t } = useTranslation()
  return <>
    <PageHeading title={t("workspaceSettings")} />
    <Card className="w-full max-w-2xl">
      <CardHeader><CardTitle>{t("workspacePreferences")}</CardTitle></CardHeader>
      <CardContent><Preferences /></CardContent>
    </Card>
  </>
}
function ProfileRegistration() {
  const { session } = useAuth()
  const profile = useQuery({ queryKey: ["profile", session?.user.id], queryFn: () => api("/profiles/me", session!.user.id, z.object({ id: z.guid(), email: z.string().nullable() }), { method: "POST" }) })
  return profile.isError ? <Failure error={profile.error}/> : null
}
function SignIn() {
  const { t } = useTranslation()
  const adminLogin = useLocation().pathname === "/admin"
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [usePassword, setUsePassword] = useState(adminLogin)
  const [sent, setSent] = useState(false)
  const [error, setError] = useState(false)
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!z.email().safeParse(email).success || (usePassword && !password)) { setError(true); return }
    const result = usePassword
      ? await browserAuth.signInWithPassword({ email, password })
      : await browserAuth.signInWithOtp({ email })
    setError(!!result.error)
    setSent(!usePassword && !result.error)
    setPassword("")
  }
  return <main className="mx-auto grid min-h-svh max-w-5xl content-center gap-5 p-4 sm:p-8 md:grid-cols-2 md:items-stretch md:gap-8">
    <div className="folio-band flex flex-col justify-center gap-3 rounded-xl border bg-folio-jade p-6 text-folio-jade-ink sm:p-9">
      <BrandMark className="text-4xl" />
      <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">EduMentor <small>AI</small></h1>
      <p className="max-w-sm text-base">{t("workspaceDescription")}</p>
    </div>
    <div className="grid gap-4">
    <section className={panelClass}>
      <h2 className="mb-2 text-xl font-medium">{adminLogin ? t("adminSignIn") : t("signIn")}</h2>
      <p className="mb-5 text-sm text-muted-foreground">{adminLogin ? t("adminSignInHint") : usePassword ? t("passwordSignInHint") : t("signInHint")}</p>
      {<form className="flex flex-col gap-4" onSubmit={event => void submit(event)}>
        <label className="text-sm">{t("email")}<input className={inputClass} type="email" required value={email} onChange={event => setEmail(event.target.value)} /></label>
        {!adminLogin && <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={usePassword} onChange={event => { setUsePassword(event.target.checked); setPassword(""); setError(false); setSent(false) }} />{t("signInWithPassword")}</label>}
        {usePassword && <label className="text-sm">{t("password")}<input className={inputClass} type="password" autoComplete="current-password" required value={password} onChange={event => setPassword(event.target.value)} /></label>}
        <Button type="submit">{usePassword ? t("signIn") : t("sendLink")}</Button>
      </form>}
      {error && <Notice error>{t("requestError")}</Notice>}{sent && <Notice>{t("linkSent")}</Notice>}
    </section><Preferences/></div>
  </main>
}
function OpenScope() {
  const { t } = useTranslation(); const navigate = useNavigate(); const [kind,setKind]=useState("organization"); const [id,setId]=useState(""); const [invalid,setInvalid]=useState(false)
  function submit(e:FormEvent) { e.preventDefault(); if(!z.guid().safeParse(id).success){setInvalid(true);return};navigate(kind==="organization"?`/organizations/${id}`:`/institutions/${id}`) }
  return <form className="flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={submit}><label className="text-sm">{t("scopeType")}<select className={inputClass} value={kind} onChange={e=>setKind(e.target.value)}><option value="organization">{t("organization")}</option><option value="institution">{t("institution")}</option></select></label><label className="min-w-0 flex-1 text-sm">{t("scopeId")}<input className={inputClass} value={id} onChange={e=>{setId(e.target.value);setInvalid(false)}} placeholder="UUID" /></label><Button type="submit">{t("open")}</Button>{invalid && <Notice error>{t("invalidId")}</Notice>}</form>
}
function Overview() {
  const { t } = useTranslation()
  return <>
    <PageHeading title={t("overview")} description={t("workspaceDescription")} />
    <Card>
      <CardHeader><CardTitle>{t("myScopes")}</CardTitle></CardHeader>
      <CardContent><ContextScopes /></CardContent>
    </Card>
    <details className={panelClass}>
      <summary className="cursor-pointer font-medium">{t("openScope")}</summary>
      <div className="mt-4"><OpenScope /></div>
    </details>
  </>
}
function Requests() {
  const {t}=useTranslation(); const {session}=useAuth(); const qc=useQueryClient(); const [name,setName]=useState(""); const [evidence,setEvidence]=useState(""); const [type,setType]=useState<"PRIVATE"|"OTHER">("PRIVATE")
  const pending=useQuery({queryKey:["requests",session?.user.id],queryFn:()=>api("/organization-requests",session!.user.id,z.array(requestSchema))})
  const create=useMutation({mutationFn:()=>api("/organization-requests",session!.user.id,z.object({id:z.guid(),status:z.string()}),{method:"POST",body:JSON.stringify({proposed_name:name,organization_type:type,evidence_ref:evidence})}),onSuccess:()=>{setName("");setEvidence("");void qc.invalidateQueries({queryKey:["requests",session?.user.id]})}})
  return <>
    <PageHeading title={t("requests")} />
    <DirectorTransferQueue userId={session!.user.id} />
    <section className={panelClass}><h2 className="mb-4 text-lg font-medium">{t("requestOrganization")}</h2><form className="grid gap-4 sm:grid-cols-2" onSubmit={e=>{e.preventDefault();create.mutate()}}><label className="text-sm">{t("name")}<input className={inputClass} value={name} minLength={2} maxLength={200} onChange={e=>setName(e.target.value)} required /></label><label className="text-sm">{t("type")}<select className={inputClass} value={type} onChange={e=>setType(e.target.value as "PRIVATE"|"OTHER")}><option value="PRIVATE">{t("private")}</option><option value="OTHER">{t("other")}</option></select></label><label className="text-sm sm:col-span-2">{t("evidence")}<input className={inputClass} value={evidence} minLength={3} maxLength={1000} onChange={e=>setEvidence(e.target.value)} required /></label><Button className="w-fit" disabled={create.isPending}>{t("submit")}</Button></form><Failure error={create.error}/>{create.isSuccess && <Notice>{t("saved")}</Notice>}</section>
    <section className={panelClass}><h2 className="mb-4 text-lg font-medium">{t("pendingRequests")}</h2>{pending.isPending?<Notice>{t("loading")}</Notice>:pending.error instanceof ApiError && pending.error.status===403?<Notice>{t("reviewerOnly")}</Notice>:pending.isError?<Failure error={pending.error}/>:pending.data?.length?<ul className="divide-y divide-border">{pending.data.map(r=><li className="flex justify-between gap-3 py-3" key={r.id}><span>{r.proposed_name}</span><span className="text-sm text-muted-foreground">{r.organization_type}</span></li>)}</ul>:<Notice>{t("empty")}</Notice>}</section>
  </>
}
function Organization({ unassigned = false }: { unassigned?: boolean }) {
  const { t } = useTranslation()
  const { organizationId: id } = useParams()
  const { session } = useAuth()
  const userId = session!.user.id
  const valid = z.guid().safeParse(id).success
  const context = useQuery({ ...contextOptions(userId), enabled: valid })
  const organization = context.data?.organizations.find(item => item.id === id)
  const isMep = organization?.organization_type === "MEP"
  const territory = useQuery({ ...regionalDirectoryOptions(userId, id ?? ""), enabled: valid && unassigned && isMep })
  if (!valid || !id) return <Notice error>{t("invalidId")}</Notice>
  if (context.isPending) return <Notice>{t("loading")}</Notice>
  if (context.isError) return <Failure error={context.error} />
  if (isMep && !unassigned) return <MepOrganizationPage id={id} name={organization.name} userId={userId} />
  if (unassigned) {
    if (!isMep) return <Notice error>{t("territoryUnavailable")}</Notice>
    if (territory.isPending) return <Notice>{t("loading")}</Notice>
    if (territory.isError) return <Failure error={territory.error} />
    if (!territory.data.can_view_unassigned) return <Notice error>{t("forbidden")}</Notice>
  }
  return <OrganizationInstitutions key={`${id}/${unassigned}`} id={id} organizationName={organization?.name} unassigned={unassigned}
    management={unassigned ? territory.data?.management : undefined} />
}

function OrganizationInstitutions({ id, organizationName, unassigned, management }: {
  id: string
  organizationName?: string
  unassigned: boolean
  management?: TerritoryManagement
}) {
  const { t } = useTranslation()
  const { session } = useAuth()
  const cache = useQueryClient()
  const [name, setName] = useState("")
  const [type, setType] = useState("")
  const [createOpen, setCreateOpen] = useState(false)
  const institutions = useQuery({
    queryKey: ["institutions", session?.user.id, id, { unassigned }],
    queryFn: ({signal}) => api(`/organizations/${id}/institutions${unassigned ? "?unassigned=true" : ""}`, session!.user.id, z.array(institutionSchema), { signal }),
  })
  const create = useMutation({
    mutationFn: () => api(`/organizations/${id}/institutions`, session!.user.id, institutionSchema, {
      method: "POST",
      headers: { "Idempotency-Key": crypto.randomUUID() },
      body: JSON.stringify(institutionInput.parse({ name, institution_type: type })),
    }),
    onSuccess: () => {
      setName("")
      setType("")
      setCreateOpen(false)
      toast.success(t("saved"))
      void cache.invalidateQueries({ queryKey: ["institutions", session?.user.id, id] })
      void cache.invalidateQueries({ queryKey: ["institution-directory", session?.user.id] })
    },
  })
  return <>
    <Link className="w-fit text-sm underline underline-offset-4" to={unassigned ? `/organizations/${id}` : "/"}>{unassigned ? organizationName ?? t("organization") : t("overview")}</Link>
    <PageHeading title={unassigned ? t("territoryUnassignedCenters") : organizationName ?? t("organization")} />
    {institutions.isPending ? <Notice>{t("loading")}</Notice> : institutions.isError ? <Failure error={institutions.error} /> : (
      <section className={panelClass}>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-lg font-medium">{t("institutions")}</h2>
          {!unassigned && <FormDialog open={createOpen} onOpenChange={setCreateOpen} title={t("createInstitution")} trigger={t("createInstitution")} pending={create.isPending}>
            <form className="grid gap-4 sm:grid-cols-2" onSubmit={event => { event.preventDefault(); create.mutate() }}>
              <label className="text-sm">{t("name")}<input className={inputClass} value={name} minLength={2} maxLength={200} onChange={event => setName(event.target.value)} required /></label>
              <label className="text-sm">{t("institutionType")}<input className={inputClass} value={type} minLength={2} maxLength={80} onChange={event => setType(event.target.value)} required /></label>
              <Button type="submit" className="w-fit" disabled={create.isPending}>{t("create")}</Button>
            </form>
            <Failure error={create.error} />
          </FormDialog>}
        </div>
        {institutions.data.length ? <ul className="divide-y">
          {institutions.data.map(item => <li key={item.id} className="py-3">
            <div className="flex flex-wrap justify-between gap-2">
              <Link className="font-medium underline underline-offset-4" to={`/institutions/${item.id}`}>{item.name}</Link>
              <span className="text-sm text-muted-foreground">{t(`status_${item.status}`, item.status)}</span>
            </div>
            <OrganizationActions institution={item} />
            {management?.assign && <TerritorialCenterActions scope={{ userId: session!.user.id, organizationId: id }}
              institution={item} management={{ ...management, director: false, propose: false }} />}
          </li>)}
        </ul> : <Notice>{t("emptyInstitutions")}</Notice>}
      </section>
    )}
  </>
}
function Institution() {
  const { t } = useTranslation()
  const { institutionId: id } = useParams()
  const { session } = useAuth()
  const [params] = useSearchParams()
  const detail = useInstitutionDetail(id ?? "")
  if (!id || !z.guid().safeParse(id).success) return <Notice error>{t("invalidId")}</Notice>
  const base = "/institutions/" + id
  const staff = params.get("section") === "staff"
  const routes = [
    { label: t("overview"), to: base, active: !staff },
    { label: t("staff"), to: base + "?section=staff", active: staff },
  ]
  const resources = [
    { label: t("curriculum:curriculum"), description: t("academic:curriculumResourceDescription"), to: base + "/curriculum" },
    { label: t("academic:myClassrooms"), description: t("academic:classroomsResourceDescription"), to: base + "/classrooms" },
  ]
  return <>
    <InstitutionBreadcrumb data={detail.data} />
    <PageHeading title={detail.data?.name ?? t(detail.isPending ? "loading" : "institution")} />
    <NavigationMenu aria-label={t("institution")} className="min-w-0 border-b pb-2">
      <NavigationMenuList>
        {routes.map(item => <NavigationMenuItem key={item.to}>
          <NavigationMenuLink render={<Link to={item.to} />} active={item.active}>
            {item.label}
          </NavigationMenuLink>
        </NavigationMenuItem>)}
        <NavigationMenuItem>
          <NavigationMenuTrigger>{t("academic:academicResources")}</NavigationMenuTrigger>
          <NavigationMenuContent className="w-80 max-w-[calc(100vw-2rem)] p-1.5">
            <ul className="grid gap-1">
              {resources.map(resource => <li key={resource.to}>
                <NavigationMenuLink render={<Link to={resource.to} />} className="grid gap-1 rounded-md p-2.5 text-sm hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring">
                  <span className="font-medium">{resource.label}</span>
                  <span className="text-muted-foreground">{resource.description}</span>
                </NavigationMenuLink>
              </li>)}
            </ul>
          </NavigationMenuContent>
        </NavigationMenuItem>
      </NavigationMenuList>
    </NavigationMenu>
    {staff ? <section className={panelClass}>
      {session && <StaffPanel key={session.user.id + "/" + id} userId={session.user.id} institutionId={id} />}
    </section> : <>
      <InstitutionOverview query={detail} />
      <div className="flex flex-wrap items-center gap-4">
        <AcademicAccess institutionId={id} />
        <GuardianAccess institutionId={id} />
        <StudentAccess institutionId={id} />
      </div>
    </>}
  </>
}
function AcademicAccess({institutionId}: {institutionId:string}) { const {t}=useTranslation();const {session}=useAuth();const access=useQuery({queryKey:["academic-access",institutionId,session?.user.id],queryFn:()=>api(`/institutions/${institutionId}/academic/capabilities`,session!.user.id,z.object({manage:z.boolean(),my_groups:z.boolean()}))});if(!access.data)return null;return <nav aria-label={t("academic:academicNavigation")} className="flex flex-wrap gap-4 text-sm">{access.data.manage&&<Link className="underline" to={`/institutions/${institutionId}/academic/campuses`}>{t("academic:academic")}</Link>}{access.data.manage&&<Link className="underline" to={`/institutions/${institutionId}/students`}>{t("students:title")}</Link>}</nav>}
function StudentAccess({ institutionId }: { institutionId: string }) {
  const { session } = useAuth()
  const { t } = useTranslation("students")
  const own = useQuery({
    queryKey: ["own-attendance", institutionId, session?.user.id],
    queryFn: () => api(`/institutions/${institutionId}/my/attendance`, session!.user.id, z.array(z.object({ occurs_on: z.string(), status: z.enum(["present", "absent", "late"]), justified: z.boolean() }))),
  })
  return own.isSuccess ? <Link className="text-sm underline" to={`/institutions/${institutionId}/my-record`}>{t("myAcademicRecord")}</Link> : null
}
function GuardianAccess({ institutionId }: { institutionId: string }) {
  const { session } = useAuth()
  const { t } = useTranslation("students")
  const linked = useQuery({
    queryKey: ["guardian-students", institutionId, session?.user.id],
    queryFn: () => api(`/institutions/${institutionId}/guardians/me/students`, session!.user.id, z.array(z.object({ record_id: z.guid(), display_name: z.string(), relationship_type: z.string(), can_view_attendance: z.boolean(), can_view_grades: z.boolean() }))),
  })
  return linked.data?.length ? <Link className="text-sm underline" to={`/institutions/${institutionId}/guardians`}>{t("myLinkedStudents")}</Link> : null
}
function Shell() {
  const { t } = useTranslation()
  const { session } = useAuth()
  if (!session) return null

  return (
    <TooltipProvider>
      <SidebarProvider>
        <a href="#workspace-content" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-card focus:p-2">{t("skipToContent")}</a>
        <AppSidebar userId={session.user.id} email={session.user.email} onSignOut={() => {
          void browserAuth.signOut().then(result => { if (result.error) toast.error(t("requestError")) })
        }} />
        <SidebarInset className="min-w-0">
          <header className="flex min-h-16 items-center justify-between gap-2 border-b px-4 sm:px-7 lg:px-10">
            <div className="flex min-w-0 items-center gap-2">
              <SidebarTrigger aria-label={t("toggleSidebar")} />
              <span className="truncate text-sm font-medium">{t("workspace")}</span>
            </div>
          </header>
          <div id="workspace-content" tabIndex={-1} className="mx-auto flex w-full min-w-0 max-w-[82rem] flex-col gap-5 px-4 py-6 sm:px-7 lg:gap-6 lg:px-10 lg:py-8">
            <ProfileRegistration />
            <Suspense fallback={<p role="status">{t("loading")}</p>}>
            <Routes>
              <Route path="/" element={<Overview/>}/>
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="/requests" element={<Requests/>}/>
              <Route path="/admin" element={<AdminPage/>}/>
              <Route path="/organizations/:organizationId" element={<Organization/>}/>
              <Route path="/organizations/:organizationId/regional-directorates/:regionId" element={<RegionalDirectoratePage />} />
              <Route path="/organizations/:organizationId/unassigned-institutions" element={<Organization unassigned />} />
              <Route path="/organizations/:organizationId/academic-catalog" element={<OrganizationCatalog />}/>
              <Route path="/organizations/:organizationId/academic-oversight" element={<AcademicOversight />}/>
              <Route path="/institutions" element={<InstitutionDirectoryPage />} />
              <Route path="/institutions/:institutionId" element={<Institution/>}/>
              <Route path="/institutions/:institutionId/academic/:resource" element={<AcademicPage/>}/>
              <Route path="/institutions/:institutionId/academic-catalog" element={<InstitutionCatalog />}/>
              <Route path="/institutions/:institutionId/my-groups" element={<ClassroomIndex/>}/>
              <Route path="/institutions/:institutionId/students" element={<StudentsPage/>}/>
              <Route path="/institutions/:institutionId/guardians" element={<GuardianStudentsPage/>}/>
              <Route path="/institutions/:institutionId/my-record" element={<MyAcademicRecordPage/>}/>
              <Route path="/institutions/:institutionId/curriculum" element={<CurriculumPage/>}/>
              <Route path="/classrooms" element={<AllClassroomsPage/>}/>
              <Route path="/classrooms/new" element={<CreateClassroomPage/>}/>
              <Route path="/institutions/:institutionId/classrooms/new" element={<CreateClassroomPage/>}/>
              <Route path="/institutions/:institutionId/classrooms" element={<ClassroomIndex/>}/>
              <Route path="/institutions/:institutionId/classrooms/:groupId" element={<ClassroomPage/>}/>
              <Route path="/institutions/:institutionId/classrooms/:groupId/insights" element={<Suspense fallback={<p role="status">{t("loading")}</p>}><InsightsPage/></Suspense>}/>
              <Route path="/institutions/:institutionId/classrooms/:groupId/attendance" element={<AttendancePage/>}/>
              <Route path="/institutions/:institutionId/classrooms/:groupId/grades" element={<GradebookPage/>}/>
              <Route path="/institutions/:institutionId/classrooms/:groupId/attempts/:attemptId" element={<AttemptPage/>}/>
              <Route path="*" element={<Notice>{t("notFound")}</Notice>}/>
            </Routes>
            </Suspense>
          </div>
        </SidebarInset>
      </SidebarProvider>
    </TooltipProvider>
  )
}
function Content(){const {session,loading}=useAuth();const {t}=useTranslation();if(loading)return <Notice>{t("loading")}</Notice>;return session?<Shell/>:<SignIn/>}
export function App() {
  const { theme } = useTheme()
  return (
    <QueryClientProvider client={client}>
      <AuthProvider>
        <BrowserRouter>
          <NuqsAdapter>
            <Content />
            <Toaster position="bottom-right" theme={theme} />
          </NuqsAdapter>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  )
}
