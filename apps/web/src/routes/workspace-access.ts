import type { WorkspaceContext } from "../features/institutional/directory"
import { ApiError } from "../services/http"

export function isRouteAccessDenied(error: unknown, hiddenResource = false) {
  return error instanceof ApiError &&
    (error.status === 403 || (hiddenResource && error.status === 404))
}

export function workspaceAccess(pathname: string, context: WorkspaceContext | undefined) {
  const [area, id, section, resource, child] = pathname.toLowerCase().split("/").filter(Boolean)
  const organization = context?.organizations.find(item => item.id === id)
  const institution = context?.institutions.find(item => item.id === id && item.status === "active")
  const managementRoute = area === "institutions" &&
    (section === "academic" || section === "academic-catalog" || section === "students" ||
      (section === "classrooms" && resource === "new"))
  const classroomRoute = area === "institutions" && section === "classrooms" && resource !== "new"
  const staffClassroom = classroomRoute && ["attendance", "grades", "insights"].includes(child ?? "")
  const guardians = area === "institutions" && section === "guardians"
  const requiresContext = area === "organizations" || area === "teacher-library" ||
    managementRoute || classroomRoute || guardians ||
    (area === "institutions" && ["my-groups", "my-record", "curriculum"].includes(section ?? ""))

  let allowed = true
  if (context && requiresContext) {
    if (area === "organizations") {
      allowed = !!organization
      if (section === "academic-catalog" || section === "academic-guidelines") {
        allowed = organization?.can_manage_catalog === true &&
          (section !== "academic-guidelines" || organization.organization_type === "MEP")
      } else if (section === "academic-oversight") {
        allowed = organization?.can_read_academic_directory === true
      } else if (section === "temporary-teachers") {
        allowed = organization?.can_register_teachers === true
      }
    } else if (area === "teacher-library") {
      allowed = context.institutions.some(item => item.status === "active" && item.has_teacher_role)
    } else {
      allowed = !!institution
      if (managementRoute) allowed = !!institution && institution.can_manage_academic !== false
      if (guardians) allowed = institution?.has_guardian_role === true
      if (section === "my-groups") allowed = institution?.has_teacher_role === true
    }
  }

  return {
    allowed, requiresContext,
    institutionId: id ?? "",
    classroomId: classroomRoute ? resource : undefined,
    teacherRequired: staffClassroom || child === "activities",
    staffClassroom,
    verifyManagement: !!institution && institution.can_manage_academic === undefined &&
      (managementRoute || staffClassroom),
    manager: institution?.can_manage_academic === true,
  }
}
