import unittest
from datetime import datetime, timezone
from unittest import mock
import urllib.error

from baymaxxing.domain.models import Location
from baymaxxing.providers.base import ProviderError
from baymaxxing.providers.open_meteo import OpenMeteoProvider, default_http_get

NOW = datetime(2026, 12, 18, 10, 30, tzinfo=timezone.utc)
DHAKA = Location(1, "Dhaka", "Dhaka", 23.8103, 90.4125)


def hour(day, h):
    return f"2026-12-{day:02d}T{h:02d}:00"


def hourly_block(times, aqi):
    return {
        "time": times,
        "us_aqi": aqi,
        "pm2_5": [50.0] * len(times),
        "pm10": [None] * len(times),
    }


class ProviderTest(unittest.TestCase):
    def make(self, response):
        self.urls = []

        def fake_get(url):
            self.urls.append(url)
            return response

        return OpenMeteoProvider(http_get=fake_get, now=lambda: NOW)

    def test_current_maps_values_and_keeps_missing_as_none(self):
        provider = self.make(
            {"current": {"time": hour(18, 10), "us_aqi": 161.4, "pm2_5": 70.2, "ozone": 12.0}}
        )
        record = provider.fetch_current(DHAKA)
        self.assertEqual(record.aqi, 161)
        self.assertEqual(record.pm25, 70.2)
        self.assertEqual(record.o3, 12.0)
        self.assertIsNone(record.pm10)
        self.assertEqual(record.time, datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc))
        self.assertIn("latitude=23.8103", self.urls[0])
        self.assertIn("timezone=GMT", self.urls[0])

    def test_current_with_no_values_raises(self):
        provider = self.make({"current": {"time": hour(18, 10), "us_aqi": None, "pm2_5": None}})
        with self.assertRaises(ProviderError):
            provider.fetch_current(DHAKA)

    def test_missing_current_block_raises(self):
        with self.assertRaises(ProviderError):
            self.make({}).fetch_current(DHAKA)

    def test_forecast_returns_next_24_hours_from_now(self):
        times = [hour(18, h) for h in range(24)] + [hour(19, h) for h in range(24)]
        provider = self.make({"hourly": hourly_block(times, list(range(100, 148)))})
        forecast = provider.fetch_forecast(DHAKA)
        self.assertEqual(len(forecast.points), 24)
        self.assertEqual(forecast.points[0].time.hour, 10)
        self.assertEqual(forecast.points[0].aqi, 110)
        self.assertEqual(forecast.method, "Open-Meteo")

    def test_forecast_skips_missing_values(self):
        times = [hour(18, 10), hour(18, 11), hour(18, 12)]
        provider = self.make({"hourly": hourly_block(times, [90, None, 95])})
        self.assertEqual([p.aqi for p in provider.fetch_forecast(DHAKA).points], [90, 95])

    def test_forecast_with_no_data_returns_none(self):
        provider = self.make({"hourly": hourly_block([hour(18, 11)], [None])})
        self.assertIsNone(provider.fetch_forecast(DHAKA))

    def test_history_drops_future_and_empty_hours(self):
        times = [hour(17, 9), hour(17, 10), hour(18, 11)]
        block = hourly_block(times, [80, None, 120])
        block["pm2_5"] = [30.0, None, 60.0]
        records = self.make({"hourly": block}).fetch_history(DHAKA, 7)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].aqi, 80)
        self.assertIn("past_days=7", self.urls[0])

    def test_history_days_are_limited(self):
        provider = self.make({"hourly": hourly_block([], [])})
        provider.fetch_history(DHAKA, 500)
        self.assertIn("past_days=92", self.urls[0])

    def test_location_without_coordinates_raises(self):
        provider = self.make({})
        with self.assertRaises(ProviderError):
            provider.fetch_current(Location(2, "Nowhere", "Dhaka"))
        self.assertEqual(self.urls, [])

    def test_error_response_raises(self):
        provider = self.make({"error": True, "reason": "bad request"})
        with self.assertRaises(ProviderError):
            provider.fetch_current(DHAKA)

    def test_network_failure_raises_provider_error(self):
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("offline")):
            with self.assertRaises(ProviderError):
                default_http_get("https://example.com")


if __name__ == "__main__":
    unittest.main()
