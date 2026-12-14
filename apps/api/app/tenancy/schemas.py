import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class OrganizationRequestIn(BaseModel):
    proposed_name: str = Field(min_length=2, max_length=200)
    organization_type: Literal["PRIVATE", "OTHER"]
    evidence_ref: str = Field(min_length=3, max_length=1000)


class OrganizationIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    organization_type: Literal["MEP", "INA", "PRIVATE", "OTHER"]
    evidence_ref: str = Field(min_length=3, max_length=1000)


class AuthorityIn(BaseModel):
    user_id: uuid.UUID
    jurisdiction: str | None = Field(default=None, max_length=100)
    evidence_ref: str = Field(min_length=3, max_length=1000)


class InstitutionFields(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    institution_type: str = Field(min_length=2, max_length=80)
    official_code: str | None = Field(default=None, max_length=80)
    jurisdiction: str | None = Field(default=None, max_length=100)
    province: str | None = Field(default=None, max_length=100)
    canton: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    map_coordinates: str | None = Field(default=None, max_length=64)

    @field_validator("map_coordinates")
    @classmethod
    def validate_coordinates(cls, value: str | None) -> str | None:
        if value is None:
            return None
        match = re.fullmatch(r"\s*([+-]?\d+(?:\.\d+)?)\s*,\s*([+-]?\d+(?:\.\d+)?)\s*", value)
        if match is None:
            raise ValueError("Use latitude and longitude separated by a comma")
        latitude, longitude = map(float, match.groups())
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError("Coordinates out of range")
        return f"{latitude:.6f},{longitude:.6f}"


class InstitutionIn(InstitutionFields):
    circuit_id: uuid.UUID | None = None


DelegableStaffRole = Literal["administrator", "teacher", "student", "guardian"]


class StaffInvitationIn(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    role_name: DelegableStaffRole


class InvitationAcceptIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)


class DirectorIn(BaseModel):
    candidate_user_id: uuid.UUID
    reason: str = Field(min_length=5, max_length=1000)


class DirectorQueueItem(BaseModel):
    id: uuid.UUID
    institution_id: uuid.UUID
    institution_name: str
    candidate_user_id: uuid.UUID
    status: str
    reason: str
    action: Literal["accept", "approve", "execute"] | None


class StatusIn(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


class StaffStatusIn(BaseModel):
    status: Literal["active", "suspended"]


class EntityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    status: str


class ProfileOut(BaseModel):
    id: uuid.UUID
    email: str | None


class ScopeOut(BaseModel):
    id: uuid.UUID
    name: str
    status: str


class OrganizationScopeOut(ScopeOut):
    organization_type: Literal["MEP", "INA", "PRIVATE", "OTHER"]
    can_manage_catalog: bool
    can_read_academic_directory: bool = False
    can_register_teachers: bool = False


class InstitutionScopeOut(ScopeOut):
    has_teacher_role: bool = False
    can_manage_academic: bool
    has_guardian_role: bool
    guardian_only: bool


class MyContextOut(BaseModel):
    organizations: list[OrganizationScopeOut]
    institutions: list[InstitutionScopeOut]


class PlatformCapabilitiesOut(BaseModel):
    can_verify_organizations: bool


class OrganizationAdminOut(EntityOut):
    name: str
    organization_type: str


class ProfileLookupIn(BaseModel):
    email: str = Field(min_length=3, max_length=320)


class StaffInvitationOut(EntityOut):
    token: str


class AuditEventOut(BaseModel):
    id: uuid.UUID
    action: str
    target_id: uuid.UUID | None
    created_at: datetime


class OrganizationRequestOut(EntityOut):
    proposed_name: str
    organization_type: str
    evidence_ref: str
    requester_id: uuid.UUID


class StaffOut(EntityOut):
    user_id: uuid.UUID
    email: str | None = None
    display_name: str | None = None
    roles: list[str] = Field(default_factory=list)
    can_suspend: bool = False
    can_reactivate: bool = False
    can_revoke: bool = False


class StaffCapabilitiesOut(BaseModel):
    invite_roles: list[DelegableStaffRole]


class InstitutionOut(EntityOut):
    name: str
    governing_organization_id: uuid.UUID


class InstitutionDetailOut(InstitutionOut):
    institution_type: str
    director_user_id: uuid.UUID | None
    organization_name: str
    regional_directorate_id: uuid.UUID | None
    regional_directorate_name: str | None
    circuit_id: uuid.UUID | None
    circuit_name: str | None
    can_browse_region: bool


class InstitutionDirectoryItem(InstitutionOut):
    organization_name: str
    institution_type: str
    official_code: str | None
    circuit_id: uuid.UUID | None
    circuit_name: str | None


class InstitutionDirectoryOut(BaseModel):
    items: list[InstitutionDirectoryItem]
    next_cursor: str | None
