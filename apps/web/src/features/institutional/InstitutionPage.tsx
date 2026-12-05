import { NavigationMenu, NavigationMenuContent, NavigationMenuItem, NavigationMenuLink, NavigationMenuList, NavigationMenuTrigger } from "@workspace/ui/components/navigation-menu"
import { PageHeading } from "../../components/WorkspaceUI"
import { Link, useParams, useSearchParams } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { useAuth } from "../auth/provider"
import { api } from "../../services/http"
import { StaffPanel } from "./StaffPanel"
import { InstitutionBreadcrumb, InstitutionOverview, useInstitutionDetail } from "./InstitutionOverview"
import { Notice } from "../../components/RequestFeedback"

const panelClass = "rounded-lg border border-border bg-card p-5"

export function InstitutionPage() {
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
function AcademicAccess({institutionId}: {institutionId:string}) { const {t}=useTranslation();const {session}=useAuth();const access=useQuery({queryKey:["academic-access",institutionId,session?.user.id],queryFn:()=>api(`/institutions/${institutionId}/academic/capabilities`,session!.user.id,z.object({manage:z.boolean(),my_groups:z.boolean()}))});if(!access.data)return null;return <nav aria-label={t("academic:academicNavigation")} className="flex flex-wrap gap-4 text-sm">{access.data.manage&&<Link className="underline" to={`/institutions/${institutionId}/academic/campuses`}>{t("academic:academic")}</Link>}{access.data.manage&&<Link className="underline" to={`/institutions/${institutionId}/students/search`}>{t("students:title")}</Link>}</nav>}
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
