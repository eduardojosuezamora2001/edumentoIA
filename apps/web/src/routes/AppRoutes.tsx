import { lazy } from "react"
import { Navigate, Route, Routes, useLocation, useMatch } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { InstitutionDirectoryPage } from "../features/institutional/InstitutionDirectoryPage"
import { RegionalDirectoratePage } from "../features/institutional/TerritorialPages"
import { useAuth } from "../features/auth/provider"
import { contextOptions, isFamilyOnly, platformCapabilitiesOptions } from "../features/institutional/directory"
import { ClassroomIndex } from "../features/classroom/ClassroomIndex"
import { AllClassroomsPage } from "../features/classroom/ClassroomDirectory"
import { Notice } from "../components/RequestFeedback"
import { PageLoading } from "../components/PageLoading"
import { SignInPage } from "../features/auth/SignInPage"
import { EnrollmentActivationPage } from "../features/auth/EnrollmentActivationPage"
import { OverviewPage } from "../features/institutional/OverviewPage"
import { RequestsPage } from "../features/institutional/RequestsPage"
import { OrganizationPage } from "../features/institutional/OrganizationPage"
import { InstitutionPage } from "../features/institutional/InstitutionPage"
import { SettingsPage } from "./SettingsPage"
import { AccountProfile } from "../features/auth/AccountProfile"
import { WorkspaceLayout } from "./WorkspaceLayout"
import { workspaceAccess, isRouteAccessDenied } from "./workspace-access"
import { accessSchema, classroomManagementOptions, pathFor } from "../services/classroom"
import { api } from "../services/http"
import { z } from "zod"

const TeacherLibraryPage = lazy(() => import("../features/classroom/TeacherLibraryPage").then(module => ({ default: module.TeacherLibraryPage })))

const InsightsPage = lazy(() => import("../features/insights/InsightsPage").then((module) => ({ default: module.InsightsPage })))
const AcademicPage = lazy(() => import("../features/academic/AcademicPage").then((module) => ({ default: module.AcademicPage })))
const ClassroomPage = lazy(() => import("../features/classroom/ClassroomPage").then((module) => ({ default: module.ClassroomPage })))
const AttemptPage = lazy(() => import("../features/classroom/AttemptPage").then((module) => ({ default: module.AttemptPage })))
const ActivityResultsPage = lazy(() => import("../features/classroom/ActivityResultsPage").then((module) => ({ default: module.ActivityResultsPage })))
const CurriculumPage = lazy(() => import("../features/curriculum/CurriculumPage").then((module) => ({ default: module.CurriculumPage })))
const StudentsPage = lazy(() => import("../features/students/StudentsPage").then((module) => ({ default: module.StudentsPage })))
const InPersonEnrollmentPage = lazy(() => import("../features/students/InPersonEnrollmentPage").then(module => ({ default: module.InPersonEnrollmentPage })))
const AdminPage = lazy(() => import("../features/institutional/AdminPage").then((module) => ({ default: module.AdminPage })))
const InstitutionCatalog = lazy(() => import("../features/academic/InstitutionCatalog").then((module) => ({ default: module.InstitutionCatalog })))
const AcademicOversight = lazy(() => import("../features/academic/AcademicOversight").then((module) => ({ default: module.AcademicOversight })))
const OrganizationCatalog = lazy(() => import("../features/academic/OrganizationCatalog").then((module) => ({ default: module.OrganizationCatalog })))
const OrganizationExamGuidelinePage = lazy(() => import("../features/academic/OrganizationExamGuidelinePage").then((module) => ({ default: module.OrganizationExamGuidelinePage })))
const CreateClassroomPage = lazy(() => import("../features/classroom/CreateClassroomPage").then((module) => ({ default: module.CreateClassroomPage })))
const AttendancePage = lazy(() => import("../features/attendance/AttendancePage").then((module) => ({ default: module.AttendancePage })))
const GuardianStudentsPage = lazy(() => import("../features/students/GuardianStudentsPage").then((module) => ({ default: module.GuardianStudentsPage })))
const InstitutionTransfersPage = lazy(() => import("../features/students/InstitutionTransfers").then((module) => ({ default: module.InstitutionTransfersPage })))
const GradebookPage = lazy(() => import("../features/gradebook/GradebookPage").then((module) => ({ default: module.GradebookPage })))
const MyAcademicRecordPage = lazy(() => import("../features/students/MyAcademicRecordPage").then((module) => ({ default: module.MyAcademicRecordPage })))
const TemporaryTeacherRegistrationPage = lazy(() => import("../features/institutional/TemporaryTeacherRegistrationPage").then(module => ({ default: module.TemporaryTeacherRegistrationPage })))

function AuthenticatedRoutes() {
  const guardianPage = useMatch("/institutions/:institutionId/guardians")
  const { pathname } = useLocation()
  const { t } = useTranslation()
  const { session } = useAuth()
  const userId = session?.user.id ?? ""
  const context = useQuery({ ...contextOptions(userId), enabled: !!userId })
  const platform = useQuery({ ...platformCapabilitiesOptions(userId), enabled: !!userId })
  const policy = workspaceAccess(pathname, context.data)
  const management = useQuery({
    ...classroomManagementOptions(policy.institutionId, userId),
    enabled: !!userId && policy.allowed && policy.verifyManagement,
  })
  const adminPath = pathname.replace(/\/+$/, "").toLowerCase() === "/admin"
  const manager = policy.manager || management.data?.manage === true
  const checkingManagement = policy.verifyManagement && management.isPending
  const groupRequired = !!policy.classroomId && !(policy.staffClassroom && manager)
  const validGroup = z.guid().safeParse(policy.classroomId).success
  const checkGroup = !!userId && context.data !== undefined && policy.allowed && !checkingManagement &&
    groupRequired && validGroup
  const group = useQuery({
    queryKey: ["classroom-access", policy.institutionId, policy.classroomId, userId],
    enabled: checkGroup,
    queryFn: ({ signal }) => api(
      `${pathFor(policy.institutionId)}/classrooms/${policy.classroomId}/access`,
      userId, accessSchema, { signal },
    ),
  })
  if (!session) return null
  const resolvingFamilyAccess = isFamilyOnly(context.data, false) && platform.isPending
  const familyOnly = isFamilyOnly(context.data, platform.data?.can_verify_organizations === true)
  const familyInstitution = context.data?.institutions.find(item => item.has_guardian_role && item.status === "active")
  const waiting = (policy.requiresContext && context.isPending) || (adminPath && platform.isPending) ||
    (resolvingFamilyAccess && !guardianPage) ||
    (policy.allowed && (checkingManagement || (checkGroup && group.isPending)))
  const denied = !policy.allowed || (policy.requiresContext && isRouteAccessDenied(context.error)) ||
    (adminPath && (platform.data?.can_verify_organizations === false || isRouteAccessDenied(platform.error))) ||
    (policy.verifyManagement && !policy.staffClassroom && (management.data?.manage === false || isRouteAccessDenied(management.error))) ||
    (groupRequired && (!validGroup || isRouteAccessDenied(group.error, true) ||
      (policy.teacherRequired && group.data?.teacher === false)))
  // A failed refresh keeps the last successful data. Keep the route mounted
  // so editors retain their input, while explicit access denials still redirect.
  const accessError = (policy.requiresContext && context.isLoadingError) || (adminPath && platform.isLoadingError) ||
    (policy.verifyManagement && management.isLoadingError && !isRouteAccessDenied(management.error)) ||
    (groupRequired && group.isLoadingError)

  return (
    <WorkspaceLayout familyOnly={familyOnly}>
      {denied ? <Navigate to="/" replace /> : waiting ? <PageLoading /> : accessError ? (
        <Notice error>{t("requestError")}</Notice>
      ) : (
        <Routes>
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/profile" element={<AccountProfile />} />
          <Route path="/institutions/:institutionId/guardians" element={<GuardianStudentsPage />} />
          <Route path="/institutions/:institutionId/guardians/transfers" element={<GuardianStudentsPage transfersOnly />} />
          {familyOnly ? <>
            <Route path="/" element={familyInstitution
              ? <Navigate to={`/institutions/${familyInstitution.id}/guardians`} replace />
              : <Notice>{t("students:emptyLinkedStudents")}</Notice>} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </> : <>
            <Route path="/" element={<OverviewPage />} />
            <Route path="/requests" element={<RequestsPage />} />
            <Route path="/admin" element={<AdminPage />} />
            <Route path="/organizations/:organizationId" element={<OrganizationPage />} />
            <Route path="/organizations/:organizationId/regional-directorates/:regionId" element={<RegionalDirectoratePage />} />
            <Route path="/organizations/:organizationId/unassigned-institutions" element={<OrganizationPage unassigned />} />
            <Route path="/organizations/:organizationId/academic-catalog" element={<OrganizationCatalog />} />
            <Route path="/organizations/:organizationId/academic-guidelines/exam" element={<OrganizationExamGuidelinePage />} />
            <Route path="/organizations/:organizationId/temporary-teachers" element={<TemporaryTeacherRegistrationPage />} />
            <Route path="/organizations/:organizationId/academic-oversight" element={<AcademicOversight />} />
            <Route path="/organizations/:organizationId/academic-oversight/:personType/:profileId" element={<AcademicOversight />} />
            <Route path="/institutions" element={<InstitutionDirectoryPage />} />
            <Route path="/institutions/:institutionId" element={<InstitutionPage />} />
            <Route path="/institutions/:institutionId/academic/:resource" element={<AcademicPage />} />
            <Route path="/institutions/:institutionId/academic-catalog" element={<InstitutionCatalog />} />
            <Route path="/institutions/:institutionId/my-groups" element={<ClassroomIndex />} />
            <Route path="/institutions/:institutionId/students" element={<Navigate to="search" replace />} />
            <Route path="/institutions/:institutionId/students/search" element={<StudentsPage />} />
            <Route path="/institutions/:institutionId/students/transfers" element={<InstitutionTransfersPage />} />
            <Route path="/institutions/:institutionId/students/enrollment" element={<InPersonEnrollmentPage />} />
            <Route path="/institutions/:institutionId/my-record" element={<MyAcademicRecordPage />} />
            <Route path="/institutions/:institutionId/curriculum" element={<CurriculumPage />} />
            <Route path="/classrooms" element={<AllClassroomsPage />} />
            <Route path="/teacher-library" element={<TeacherLibraryPage />} />
            <Route path="/classrooms/new" element={<CreateClassroomPage />} />
            <Route path="/institutions/:institutionId/classrooms/new" element={<CreateClassroomPage />} />
            <Route path="/institutions/:institutionId/classrooms" element={<ClassroomIndex />} />
            <Route path="/institutions/:institutionId/classrooms/:groupId" element={<ClassroomPage />} />
            <Route path="/institutions/:institutionId/classrooms/:groupId/insights" element={<InsightsPage />} />
            <Route path="/institutions/:institutionId/classrooms/:groupId/attendance" element={<AttendancePage />} />
            <Route path="/institutions/:institutionId/classrooms/:groupId/grades" element={<GradebookPage />} />
            <Route path="/institutions/:institutionId/classrooms/:groupId/attempts/:attemptId" element={<AttemptPage />} />
            <Route path="/institutions/:institutionId/classrooms/:groupId/activities/:activityId/results" element={<ActivityResultsPage />} />
            <Route path="*" element={<Notice>{t("notFound")}</Notice>} />
          </>}
        </Routes>
      )}
    </WorkspaceLayout>
  )
}

export function AppRoutes() {
  const guardianPage = useMatch("/institutions/:institutionId/guardians")
  const { session, loading } = useAuth()
  const { t } = useTranslation()
  const { pathname } = useLocation()
  if (pathname === "/activate") return <EnrollmentActivationPage />
  if (loading) return guardianPage ? null : (
    <main className="grid min-h-dvh place-items-center px-5">
      <div role="status" className="flex flex-col items-center gap-3 text-sm text-muted-foreground">
        <span aria-hidden="true" className="size-8 rounded-full border-2 border-primary border-r-transparent motion-safe:animate-spin" />
        {t("loading")}
      </div>
    </main>
  )
  return session ? <AuthenticatedRoutes /> : <SignInPage />
}
