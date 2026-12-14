import uuid

import pytest
from pydantic import ValidationError

from app.tenancy.services.staff_mobility import StaffMobilityIn


@pytest.mark.parametrize(
    ("role", "mode", "reason"),
    [
        ("student", "move", "Staff reassignment"),
        ("guardian", "assign", "Staff reassignment"),
        ("mep_central", "assign", "Staff reassignment"),
        ("teacher", "revoke", "Staff reassignment"),
        ("teacher", "move", "     "),
    ],
)
def test_staff_mobility_rejects_unsupported_requests(role, mode, reason):
    with pytest.raises(ValidationError):
        StaffMobilityIn.model_validate(
            {
                "source_id": uuid.uuid4(),
                "destination_id": uuid.uuid4(),
                "role": role,
                "mode": mode,
                "reason": reason,
            }
        )
