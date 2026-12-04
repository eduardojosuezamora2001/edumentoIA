import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    model_validator,
)

from app.tenancy.schemas import InstitutionFields

TerritorialProfile = Literal["mep_central", "mep_regional", "mep_circuit"]
Reason = Annotated[str, Field(min_length=5, max_length=1000)]


class TerritorialInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class GrantIn(TerritorialInput):
    user_id: uuid.UUID
    profile: TerritorialProfile
    regional_directorate_id: uuid.UUID | None = None
    circuit_id: uuid.UUID | None = None
    evidence_ref: Reason
    expires_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def validate_scope(self) -> Self:
        expected = {
            "mep_central": (False, False),
            "mep_regional": (True, False),
            "mep_circuit": (False, True),
        }
        if (
            self.regional_directorate_id is not None,
            self.circuit_id is not None,
        ) != expected[self.profile]:
            raise ValueError("Scope must match the territorial profile")
        return self


class GrantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    membership_id: uuid.UUID
    organization_id: uuid.UUID
    profile: TerritorialProfile
    regional_directorate_id: uuid.UUID | None
    circuit_id: uuid.UUID | None
    granted_by: uuid.UUID
    starts_at: datetime
    expires_at: datetime | None
    revoked_at: datetime | None
    user_id: uuid.UUID | None = None


class ReasonIn(TerritorialInput):
    reason: Reason


class CircuitMoveIn(ReasonIn):
    circuit_id: uuid.UUID


class CircuitAssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    institution_id: uuid.UUID
    circuit_id: uuid.UUID
    starts_at: datetime
    ends_at: datetime | None


class ProposedInstitution(InstitutionFields):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    circuit_id: uuid.UUID


class RegisterProposal(ReasonIn):
    kind: Literal["register"]
    institution: ProposedInstitution


class AssignProposal(CircuitMoveIn):
    kind: Literal["assign"]
    institution_id: uuid.UUID


class DirectorProposal(ReasonIn):
    kind: Literal["director"]
    institution_id: uuid.UUID
    candidate_user_id: uuid.UUID


ProposalInput = Annotated[
    RegisterProposal | AssignProposal | DirectorProposal, Field(discriminator="kind")
]
proposal_input_adapter = TypeAdapter(ProposalInput)


class ReviewIn(ReasonIn):
    decision: Literal["approve", "reject"]


class ProposalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    kind: Literal["register", "assign", "director"]
    grant_id: uuid.UUID
    payload: ProposalInput
    status: Literal["pending", "approved", "rejected"]
    reason: str
    created_at: datetime
    result_id: uuid.UUID | None
    resolved_by: uuid.UUID | None
    resolved_at: datetime | None
    resolution_reason: str | None


class TerritoryUnitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str


class TerritoryUnitIn(TerritorialInput):
    code: str = Field(
        min_length=1, max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$"
    )
    name: str = Field(min_length=2, max_length=200)
    source_ref: str | None = Field(default=None, min_length=3, max_length=1000)


class TerritoryCapabilities(BaseModel):
    grant: bool = False
    assign: bool = False
    review: bool = False
    create_center: bool = False
    propose: bool = False
    director: bool = False


class RegionalDirectoryOut(BaseModel):
    items: list[TerritoryUnitOut]
    can_manage_catalog: bool
    can_view_unassigned: bool
    can_manage_territory: bool
    can_read_academic_directory: bool = False
    management: TerritoryCapabilities = Field(default_factory=TerritoryCapabilities)


class RegionalDetailOut(TerritoryUnitOut):
    circuits: list[TerritoryUnitOut]
    can_manage_territory: bool
    management: TerritoryCapabilities = Field(default_factory=TerritoryCapabilities)
