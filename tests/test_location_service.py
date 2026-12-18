"""S2-09 saved locations (+ 36-location seeding) tests."""
import unittest

from baymaxxing.data.repository import DatabaseRepository
from baymaxxing.services.auth_service import AuthService
from baymaxxing.services.location_service import (
    PREDEFINED_LOCATIONS,
    LocationError,
    LocationService,
)


class LocationServiceTest(unittest.TestCase):
    def setUp(self):
        self.repo = DatabaseRepository(":memory:")
        self.repo.initialise_schema()
        self.locations = LocationService(self.repo)
        self.auth = AuthService(self.repo)
        self.user = self.auth.register("Rawnak", "r@example.com", "passw0rd", "passw0rd")

    def tearDown(self):
        self.repo.close()

    def test_seed_36_locations_across_8_divisions_idempotently(self):
        self.assertEqual(len(PREDEFINED_LOCATIONS), 36)
        self.locations.seed_predefined()
        self.locations.seed_predefined()  # second run must not duplicate
        by_division = self.locations.by_division()
        self.assertEqual(len(by_division), 8)
        self.assertEqual(sum(len(v) for v in by_division.values()), 36)
        for locations in by_division.values():
            for location in locations:
                self.assertIsNotNone(location.latitude)
                self.assertIsNotNone(location.longitude)

    def test_save_list_unsave_and_persistence_shape(self):
        self.locations.seed_predefined()
        dhaka = self.locations.by_division()["Dhaka"][0]
        self.locations.save(self.user, dhaka)
        self.locations.save(self.user, dhaka)  # saving twice is harmless
        saved = self.locations.saved_for(self.user)
        self.assertEqual([loc.name for loc in saved], [dhaka.name])
        self.assertTrue(self.locations.is_saved(self.user, dhaka.location_id))
        self.locations.unsave(self.user, dhaka.location_id)
        self.assertEqual(self.locations.saved_for(self.user), [])

    def test_guests_can_browse_but_not_save(self):
        self.locations.seed_predefined()
        self.assertTrue(self.locations.by_division())
        dhaka = self.locations.all_locations()[0]
        with self.assertRaises(LocationError):
            self.locations.save(None, dhaka)
        with self.assertRaises(LocationError):
            self.locations.saved_for(None)
        with self.assertRaises(LocationError):
            self.locations.save(self.user, 999999)


if __name__ == "__main__":
    unittest.main()
