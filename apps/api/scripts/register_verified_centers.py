"""Register the three verified Costa Rican centers through the institution service."""

import argparse
import asyncio
import uuid

from sqlalchemy import func, or_, select

from app.core.database import create_session_factory
from app.identity_access.auth import CurrentUser
from app.tenancy.models import GoverningOrganization, Institution
from app.tenancy.schemas import InstitutionIn
from app.tenancy.services.institutions import create_institution_in_transaction

# MEP PANEA study, p. 168: Liceo de Pavas, code 3968, San José Oeste.
# DIE authorization DVM-A-DIE-DPS-0362-2024: CTP de Acosta, code 4162.
# ctpdepuriscal.ed.cr: CTP de Puriscal, Santiago, San José.
CENTERS = (
    InstitutionIn(
        name="Liceo de Pavas",
        institution_type="college",
        official_code="3968",
        province="San José",
        canton="San José",
        district="Pavas",
        jurisdiction="San José Oeste",
    ),
    InstitutionIn(
        name="Colegio Técnico Profesional de Acosta",
        institution_type="technical_college",
        official_code="4162",
        province="San José",
        canton="Acosta",
        district="San Ignacio",
        jurisdiction="Acosta",
    ),
    InstitutionIn(
        name="Colegio Técnico Profesional de Puriscal",
        institution_type="technical_college",
        province="San José",
        canton="Puriscal",
        district="Santiago",
        jurisdiction="Puriscal",
    ),
)


async def register(organization_id: uuid.UUID, authority_id: uuid.UUID):
    factory = create_session_factory()
    results = []
    async with factory.begin() as session:
        organization = await session.get(GoverningOrganization, organization_id)
        if not organization or organization.organization_type != "MEP":
            raise ValueError("A MEP organization is required")
        for data in CENTERS:
            match = func.lower(Institution.name) == data.name.lower()
            if data.official_code is not None:
                match = or_(match, Institution.official_code == data.official_code)
            existing = await session.scalar(
                select(Institution).where(
                    Institution.governing_organization_id == organization_id, match
                )
            )
            if existing is not None:
                results.append((existing.name, existing.id, existing.status))
                continue
            center = await create_institution_in_transaction(
                session,
                CurrentUser(authority_id, None),
                organization_id,
                data,
                uuid.uuid5(organization_id, data.name),
            )
            results.append((center.name, center.id, center.status))
    for result in results:
        print(*result, sep=" | ")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--organization", type=uuid.UUID, required=True)
    parser.add_argument("--authority", type=uuid.UUID, required=True)
    args = parser.parse_args()
    asyncio.run(register(args.organization, args.authority))
