"""Read-only OpenAQ v3 client for Delhi PM2.5 observations."""
import json
import time
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class AccessError(Exception):
    pass


class FeedError(Exception):
    pass


class OpenAQ:
    def __init__(self, key):
        self.key = key
        self.http = build_opener(NoRedirect())
        self.next_call = 0
        self.companions = {}

    def fetch(self, path, **params):
        url = "https://api.openaq.org/v3/" + path + "?" + urlencode(params)
        for attempt in range(3):
            time.sleep(max(0, self.next_call - time.monotonic()))
            self.next_call = time.monotonic() + 1.1
            try:
                with self.http.open(Request(url, headers={"X-API-Key": self.key}), timeout=20) as response:
                    return json.load(response)["results"]
            except HTTPError as exc:
                if exc.code in (401, 403, 429):
                    raise AccessError(f"OpenAQ HTTP {exc.code}. Check credentials or rate limit.") from None
                if exc.code < 500 or attempt == 2:
                    raise FeedError(f"HTTP {exc.code}") from None
            except (URLError, TimeoutError, ConnectionError, ValueError, KeyError):
                if attempt == 2:
                    raise FeedError("OpenAQ request or response error") from None
            time.sleep(2**attempt)

    def discover(self, now):
        self.companions.clear()
        locations = {}
        page = 1
        while True:
            rows = self.fetch("locations", bbox="76.83,28.40,77.36,28.89",
                              parameters_id=2, providers_id=168, page=page, limit=1000)
            for loc in rows:
                if (loc["provider"]["id"] != 168 or loc["isMobile"]
                        or "delhi" not in loc["name"].lower() or not loc["datetimeLast"]
                        or utc(loc["datetimeLast"]) < now - timedelta(days=30)):
                    continue
                sensors = [s["id"] for s in loc["sensors"] if is_pm(s["parameter"])]
                if sensors:
                    self.companions[loc["id"]] = loc["sensors"]
                    locations[loc["id"]] = dict(location_id=loc["id"], name=loc["name"],
                                                 sensor_ids=sensors, coordinates=loc["coordinates"])
            if len(rows) < 1000:
                return list(locations.values())
            page += 1

    def measurements(self, sensor, now):
        rows = self.fetch(f"sensors/{int(sensor)}/measurements", limit=1000,
                          datetime_from=stamp(now - timedelta(days=1, hours=1)),
                          datetime_to=stamp(now))
        if len(rows) == 1000:
            raise FeedError("Measurement response possibly truncated")
        return rows


def stamp(t):
    return t.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def utc(field):
    value = datetime.fromisoformat(field["utc"].replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("Timestamp missing UTC offset")
    return value.astimezone(timezone.utc)


def is_pm(parameter):
    return parameter["id"] == 2 and parameter["units"].replace("μ","µ") == "µg/m³"
