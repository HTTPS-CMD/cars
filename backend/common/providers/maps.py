"""Map provider abstraction. Without a configured provider, geocoding is disabled (no invented coordinates)."""
import json
import urllib.parse
import urllib.request

from common.runtime_config import rc


class MapProvider:
    name = "none"
    geocoding_enabled = False

    def geocode(self, address: str):
        return None

    def reverse(self, lat: float, lng: float):
        return None


class NeshanMapProvider(MapProvider):
    name = "neshan"

    @property
    def geocoding_enabled(self):
        return bool(rc("neshan_api_key"))

    def _get(self, url):
        req = urllib.request.Request(url, headers={"Api-Key": rc("neshan_api_key")})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())

    def geocode(self, address):
        if not self.geocoding_enabled:
            return None
        data = self._get("https://api.neshan.org/v4/geocoding?address=" + urllib.parse.quote(address))
        loc = data.get("location")
        return {"lat": loc["y"], "lng": loc["x"]} if loc else None

    def reverse(self, lat, lng):
        if not self.geocoding_enabled:
            return None
        data = self._get(f"https://api.neshan.org/v5/reverse?lat={lat}&lng={lng}")
        return data.get("formatted_address")


def get_map_provider() -> MapProvider:
    return NeshanMapProvider() if rc("map_provider") == "neshan" else MapProvider()
