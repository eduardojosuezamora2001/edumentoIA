import { lazy, Suspense } from "react"
import { Navigate, Route, Routes } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { useTranslation } from "react-i18next"
import { InstitutionDirectoryPage } from "../features/institutional/InstitutionDirectoryPage"
import { RegionalDirectoratePage } from "../features/institutional/TerritorialPages"
import { useAuth } from "../features/auth/provider"
import { contextOptions, isFamilyOnly, platformCapabilitiesOptions } from "../features/institutional/directory"
import { ClassroomIndex } from "../features/classroom/ClassroomIndex"
import { AllClassroomsPage } from "../features/classroom/ClassroomDirectory"
import { Notice } from "../components/RequestFeedback"
import { SignInPage } from "../features/auth/SignInPage"
import { OverviewPage } from "../features/institutional/OverviewPage"
import { RequestsPage } from "../features/institutional/RequestsPage"
import { OrganizationPage } from "../features/institutional/OrganizationPage"
import { InstitutionPage } from "../features/institutional/InstitutionPage"
import { SettingsPage } from "./SettingsPage"
import { WorkspaceLayout } from "./WorkspaceLayout"

const InsightsPage = lazy(() => import("../features/insights/InsightsPage").then((module) => ({ default: module.InsightsPage })))
const AcademicPage = lazy(() => import("../features/academic/AcademicPage").then((module) => ({ default: module.AcademicPage })))
const ClassroomPage = lazy(() => import("../features/classroom/ClassroomPage").then((module) => ({ default: module.ClassroomPage })))
const AttemptPage = lazy(() => import("../features/classroom/AttemptPage").then((module) => ({ default: module.AttemptPage })))
const CurriculumPage = lazy(() => import("../features/curriculum/CurriculumPage").then((module) => ({ default: module.CurriculumPage })))
const StudentsPage = lazy(() => import("../features/students/StudentsPage").then((module) => ({ default: module.StudentsPage })))
const AdminPage = lazy(() => import("../features/institutional/AdminPage").then((module) => ({ default: module.AdminPage })))
const InstitutionCatalog = lazy(() => import("../features/academic/InstitutionCatalog").then((module) => ({ default: module.InstitutionCatalog })))
const AcademicOversight = lazy(() => import("../features/academic/AcademicOversight").then((module) => ({ default: module.AcademicOversight })))
const OrganizationCatalog = lazy(() => import("../features/academic/OrganizationCatalog").then((module) => ({ default: module.OrganizationCatalog })))
const CreateClassroomPage = lazy(() => import("../features/classroom/CreateClassroomPage").then((module) => ({ default: module.CreateClassroomPage })))
const AttendancePage = lazy(() => import("../features/attendance/AttendancePage").then((module) => ({ default: module.AttendancePage })))
const GuardianStudentsPage = lazy(() => import("../features/students/GuardianStudentsPage").then((module) => ({ default: module.GuardianStudentsPage })))
const InstitutionTransfersPage = lazy(() => import("../features/students/InstitutionTransfers").then((module) => ({ default: module.InstitutionTransfersPage })))
const GradebookPage = lazy(() => import("../features/gradebook/GradebookPage").then((module) => ({ default: module.GradebookPage })))
const MyAcademicRecordPage = lazy(() => import("../features/students/MyAcademicRecordPage").then((module) => ({ default: module.MyAcademicRecordPage })))

function AuthenticatedRoutes() {
  const { t } = useTranslation()
  const { session } = useAuth()
  const userId = session?.user.id ?? ""
  const context = useQuery({ ...contextOptions(userId), enabled: !!userId })
  const platform = useQuery({ ...platformCapabilitiesOptions(userId), enabled: !!userId })
  if (!session) return null
  if (isFamilyOnly(context.data, false) && platform.isPending) {
    return <Notice>{t("loading")}</Notice>
  }
  const familyOnly = isFamilyOnly(context.data, platform.data?.can_verify_organizations === true)
  const familyInstitution = context.data?.institutions.find(item => item.has_guardian_role && item.status === "active")

  return (
    <WorkspaceLayout familyOnly={familyOnly}>
      <Suspense fallback={<p role="status">{t("loading")}</p>}>
        <Routes>
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/institutions/:institutionId/guardians" element={<GuardianStudentsPage />} />
          <Route path="/institutions/:institutionId/guardians/transfers" element={<GuardianStudentsPage transfersOnly />} />
          {familyOnly ? <Route path="*" element={familyInstitution
            ? <Navigate to={`/institutions/${familyInstitution.id}/guardians`} replace />
            : <Notice>{t("students:emptyLinkedStudents")}</Notice>} /> : <>
            <Route path="/" element={<OverviewPage />} />
            <Route path="/requests" element={<RequestsPage />} />
            <Route path="/admin" element={<AdminPage />} />
            <Route path="/organizations/:organizationId" element={<OrganizationPage />} />
            <Route path="/organizations/:organizationId/regional-directorates/:regionId" element={<RegionalDirectoratePage />} />
            <Route path="/organizations/:organizationId/unassigned-institutions" element={<OrganizationPage unassigned />} />
            <Route path="/organizations/:organizationId/academic-catalog" element={<OrganizationCatalog />} />
            <Route path="/organizations/:organizationId/academic-oversight" element={<AcademicOversight />} />
            <Route path="/institutions" element={<InstitutionDirectoryPage />} />
            <Route path="/institutions/:institutionId" element={<InstitutionPage />} />
            <Route path="/institutions/:institutionId/academic/:resource" element={<AcademicPage />} />
            <Route path="/institutions/:institutionId/academic-catalog" element={<InstitutionCatalog />} />
            <Route path="/institutions/:institutionId/my-groups" element={<ClassroomIndex />} />
            <Route path="/institutions/:institutionId/students" element={<Navigate to="search" replace />} />
            <Route path="/institutions/:institutionId/students/search" element={<StudentsPage />} />
            <Route path="/institutions/:institutionId/students/transfers" element={<InstitutionTransfersPage />} />
            <Route path="/institutions/:institutionId/my-record" element={<MyAcademicRecordPage />} />
            <Route path="/institutions/:institutionId/curriculum" element={<CurriculumPage />} />
            <Route path="/classrooms" element={<AllClassroomsPage />} />
            <Route path="/classrooms/new" element={<CreateClassroomPage />} />
            <Route path="/institutions/:institutionId/classrooms/new" element={<CreateClassroomPage />} />
            <Route path="/institutions/:institutionId/classrooms" element={<ClassroomIndex />} />
            <Route path="/institutions/:institutionId/classrooms/:groupId" element={<ClassroomPage />} />
            <Route path="/institutions/:institutionId/classrooms/:groupId/insights" element={
              <Suspense fallback={<p role="status">{t("loading")}</p>}><InsightsPage /></Suspense>
            } />
            <Route path="/institutions/:institutionId/classrooms/:groupId/attendance" element={<AttendancePage />} />
            <Route path="/institutions/:institutionId/classrooms/:groupId/grades" element={<GradebookPage />} />
            <Route path="/institutions/:institutionId/classrooms/:groupId/attempts/:attemptId" element={<AttemptPage />} />
            <Route path="*" element={<Notice>{t("notFound")}</Notice>} />
          </>}
        </Routes>
      </Suspense>
    </WorkspaceLayout>
  )
}

export function AppRoutes() {
  const { session, loading } = useAuth()
  const { t } = useTranslation()
  if (loading) return <Notice>{t("loading")}</Notice>
  return session ? <AuthenticatedRoutes /> : <SignInPage />
}
