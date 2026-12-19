"""S2-09: save preferred locations (FR-14).

Guests may browse the division-grouped locations; saving/removing a
preferred location requires login, enforced here in the service.

The 36 predefined urban locations below are S2-04's list. They are
seeded here (idempotently, on app startup) so that saved locations and
the exposure diary are usable and the Open-Meteo provider has the
latitude/longitude it needs. Coordinates are approximate city centres.
"""
from __future__ import annotations

from ..data.repository import DatabaseRepository
from ..domain.models import Location, User

# (name, division, latitude, longitude) - 36 urban locations, 8 divisions.
PREDEFINED_LOCATIONS: tuple[tuple[str, str, float, float], ...] = (
    # Dhaka division
    ("Dhaka", "Dhaka", 23.8103, 90.4125),
    ("Gazipur", "Dhaka", 23.9999, 90.4203),
    ("Narayanganj", "Dhaka", 23.6238, 90.5000),
    ("Tangail", "Dhaka", 24.2513, 89.9167),
    ("Faridpur", "Dhaka", 23.6070, 89.8429),
    ("Narsingdi", "Dhaka", 23.9223, 90.7184),
    # Chattogram division
    ("Chattogram", "Chattogram", 22.3569, 91.7832),
    ("Cox's Bazar", "Chattogram", 21.4272, 92.0058),
    ("Cumilla", "Chattogram", 23.4607, 91.1809),
    ("Feni", "Chattogram", 23.0159, 91.3976),
    ("Noakhali", "Chattogram", 22.8696, 91.0995),
    ("Brahmanbaria", "Chattogram", 23.9608, 91.1115),
    # Khulna division
    ("Khulna", "Khulna", 22.8456, 89.5403),
    ("Jashore", "Khulna", 23.1634, 89.2182),
    ("Kushtia", "Khulna", 23.9013, 89.1200),
    ("Satkhira", "Khulna", 22.7185, 89.0705),
    ("Bagerhat", "Khulna", 22.6516, 89.7859),
    # Rajshahi division
    ("Rajshahi", "Rajshahi", 24.3745, 88.6042),
    ("Bogura", "Rajshahi", 24.8465, 89.3770),
    ("Pabna", "Rajshahi", 24.0064, 89.2372),
    ("Sirajganj", "Rajshahi", 24.4533, 89.7007),
    ("Naogaon", "Rajshahi", 24.7936, 88.9318),
    # Barishal division
    ("Barishal", "Barishal", 22.7010, 90.3535),
    ("Patuakhali", "Barishal", 22.3596, 90.3299),
    ("Bhola", "Barishal", 22.6859, 90.6482),
    ("Pirojpur", "Barishal", 22.5841, 89.9720),
    # Sylhet division
    ("Sylhet", "Sylhet", 24.9045, 91.8611),
    ("Moulvibazar", "Sylhet", 24.4829, 91.7774),
    ("Habiganj", "Sylhet", 24.3745, 91.4155),
    ("Sunamganj", "Sylhet", 25.0658, 91.3950),
    # Rangpur division
    ("Rangpur", "Rangpur", 25.7439, 89.2752),
    ("Dinajpur", "Rangpur", 25.6279, 88.6332),
    ("Kurigram", "Rangpur", 25.8072, 89.6362),
    ("Gaibandha", "Rangpur", 25.3288, 89.5281),
    # Mymensingh division
    ("Mymensingh", "Mymensingh", 24.7471, 90.4203),
    ("Jamalpur", "Mymensingh", 24.9375, 89.9378),
)


class LocationError(ValueError):
    """User-facing location failure."""


def _require_user(user: User | None) -> User:
    if user is None or user.user_id is None:
        raise LocationError("Please log in to save preferred locations.")
    return user


class LocationService:
    def __init__(self, repository: DatabaseRepository) -> None:
        self._repository = repository

    def seed_predefined(self) -> int:
        """Insert the 36 predefined locations; safe to run every startup."""
        for name, division, latitude, longitude in PREDEFINED_LOCATIONS:
            self._repository.add_location(name, division, latitude, longitude)
        return len(PREDEFINED_LOCATIONS)

    def by_division(self) -> dict[str, list[Location]]:
        return self._repository.locations_by_division()

    def all_locations(self) -> list[Location]:
        return self._repository.list_locations()

    def _checked_location(self, location: Location | int) -> Location:
        location_id = location.location_id if isinstance(location, Location) else location
        if (not isinstance(location_id, int)
                or isinstance(location_id, bool)
                or not 0 < location_id <= 2**63 - 1):
            raise LocationError("That location does not exist.")
        found = self._repository.get_location(location_id)
        if found is None:
            raise LocationError("That location does not exist.")
        return found

    def save(self, user: User, location: Location | int) -> Location:
        _require_user(user)
        location = self._checked_location(location)
        try:
            self._repository.save_location(user.user_id, location.location_id)
        except Exception:
            raise LocationError(
                "Please log in to save preferred locations.") from None
        return location

    def unsave(self, user: User, location: Location | int) -> Location:
        _require_user(user)
        location = self._checked_location(location)
        self._repository.unsave_location(user.user_id, location.location_id)
        return location

    def saved_for(self, user: User) -> list[Location]:
        _require_user(user)
        return self._repository.saved_locations(user.user_id)

    def is_saved(self, user: User | None, location_id: int) -> bool:
        if user is None:
            return False
        return any(loc.location_id == location_id for loc in self.saved_for(user))
