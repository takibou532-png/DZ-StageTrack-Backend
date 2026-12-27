"""Unit tests for the applications transition table."""

import pytest

from apps.applications.models import (
    Application,
    ApplicationStatus,
    TRANSITIONS,
)

ALL_STATUSES = [status.value for status in ApplicationStatus]

EXPECTED = {
    "RECEIVED": {"IN_REVIEW", "REJECTED"},
    "IN_REVIEW": {"INTERVIEW", "REJECTED"},
    "INTERVIEW": {"ACCEPTED", "REJECTED"},
    "ACCEPTED": set(),
    "REJECTED": set(),
}


def test_statuses_are_the_five_expected():
    assert set(ALL_STATUSES) == set(EXPECTED)


@pytest.mark.parametrize("current", ALL_STATUSES)
@pytest.mark.parametrize("target", ALL_STATUSES)
def test_transition_table(current, target):
    """Every (current, target) pair is allowed iff it is in the table."""
    application = Application(status=current)

    expected = target in EXPECTED[current]
    assert application.can_transition_to(target) is expected
    assert (target in TRANSITIONS[current]) is expected


def test_final_statuses_have_no_outgoing_transitions():
    assert TRANSITIONS[ApplicationStatus.ACCEPTED] == []
    assert TRANSITIONS[ApplicationStatus.REJECTED] == []
