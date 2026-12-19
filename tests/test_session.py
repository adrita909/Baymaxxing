import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest

from baymaxxing.services.session import (
    AccessDenied, CurrentUser, Feature, PRIVATE_FEATURES, PUBLIC_FEATURES, Session,
)

USER = CurrentUser(user_id=1, name="Adrita")


def test_starts_as_guest():
    s = Session()
    assert s.is_guest and not s.is_registered
    assert s.display_name == "Guest"


@pytest.mark.parametrize("feature", [
    Feature.DASHBOARD, Feature.FORECAST, Feature.ADVICE, Feature.PLANNER,
])
def test_guest_reaches_acceptance_criteria_features(feature):
    assert Session().can_access(feature)


@pytest.mark.parametrize("feature", sorted(PRIVATE_FEATURES, key=lambda f: f.value))
def test_guest_blocked_from_private_features(feature):
    s = Session()
    assert not s.can_access(feature)
    with pytest.raises(AccessDenied):
        s.require(feature)


def test_registered_user_can_use_everything():
    s = Session()
    s.login(USER)
    # OPT-01: the admin panel additionally needs the admin role.
    assert all(s.can_access(f) for f in Feature
               if f is not Feature.ADMIN_PANEL)
    assert not s.can_access(Feature.ADMIN_PANEL)


def test_logout_and_continue_as_guest_return_to_guest():
    s = Session()
    s.login(USER)
    s.logout()
    assert s.is_guest
    s.login(USER)
    s.continue_as_guest()
    assert s.is_guest and not s.can_access(Feature.DIARY)


def test_listeners_called_on_change():
    s = Session()
    seen = []
    s.subscribe(lambda sess: seen.append(sess.is_guest))
    s.login(USER)
    s.logout()
    assert seen == [False, True]


def test_public_and_private_sets_do_not_overlap_and_cover_all():
    assert not (PUBLIC_FEATURES & PRIVATE_FEATURES)
    assert PUBLIC_FEATURES | PRIVATE_FEATURES == set(Feature)
