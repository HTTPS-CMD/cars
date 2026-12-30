"""VIN (ISO 3779) validation and decoding.

Decoding is layered so correctness is data-driven rather than hard-coded:

1. Structural decoding that is true for every VIN: length/alphabet, WMI, model-year character (position 10), check digit (informational).
2. `VinPattern` rules (admin-managed) that map WMI + positions 4-8 to a brand/model/trim/engine in *this platform's* catalog.
3. Optional external provider (NHTSA vPIC). Disabled by default (`vin_provider = local`) because it sends the VIN to a third party.

The result is always a *suggestion* the user confirms; unmatched VINs degrade to whatever could be established.
"""
import hashlib
import json
import logging
import re
import urllib.error
import urllib.request
from datetime import date

from django.core.cache import cache

from .models import PartSpec, VehicleBrand, VehicleModel, VehiclePart, VehicleTrim, VinPattern

log = logging.getLogger("cars.vin")

VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")  # ISO 3779 excludes I, O and Q
YEAR_CODES = "ABCDEFGHJKLMNPRSTVWXY123456789"  # position 10: 1980-2009, then repeats for 2010-2039
TRANSLIT = {**{str(i): i for i in range(10)}, **dict(zip("ABCDEFGH", range(1, 9))), **dict(zip("JKLMN", range(1, 6))), "P": 7, "R": 9,
            **dict(zip("STUVWXYZ", range(2, 10)))}
WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]

# Region / country by the first two VIN characters (ISO 3779 allocation). Only well-established ranges are listed.
COUNTRY_RANGES = [
    ("1A", "1Z", "آمریکا"), ("2A", "2Z", "کانادا"), ("3A", "3W", "مکزیک"), ("4A", "5Z", "آمریکا"),
    ("JA", "JT", "ژاپن"), ("KA", "KE", "کره جنوبی"), ("KL", "KR", "کره جنوبی"), ("L0", "LZ", "چین"),
    ("NA", "NE", "ایران"), ("NL", "NR", "ترکیه"), ("SA", "SM", "انگلستان"), ("VF", "VR", "فرانسه"),
    ("VS", "VW", "اسپانیا"), ("WA", "W0", "آلمان"), ("YA", "YE", "بلژیک"), ("ZA", "ZR", "ایتالیا"),
]

# Widely documented international manufacturer prefixes, used only for the display name when no pattern matches.
KNOWN_WMI = {"JTD": "Toyota", "JTN": "Toyota", "JT2": "Toyota", "KMH": "Hyundai", "KNA": "Kia", "KND": "Kia", "VF1": "Renault", "VF3": "Peugeot",
             "WVW": "Volkswagen", "WBA": "BMW", "WDB": "Mercedes-Benz", "WAU": "Audi", "LVS": "Ford (چین)", "LSV": "SAIC Volkswagen"}


def normalize_vin(raw: str) -> str:
    return re.sub(r"[\s\-]", "", (raw or "")).upper()


def check_digit_valid(vin: str) -> bool:
    try:
        total = sum(TRANSLIT[c] * w for c, w in zip(vin, WEIGHTS))
    except KeyError:
        return False
    rem = total % 11
    return vin[8] == ("X" if rem == 10 else str(rem))


def model_year_from_vin(vin: str) -> int | None:
    idx = YEAR_CODES.find(vin[9]) if len(vin) >= 10 else -1
    if idx < 0:
        return None
    latest = date.today().year + 1
    return 2010 + idx if 2010 + idx <= latest else 1980 + idx


def country_of(vin: str) -> str:
    key = vin[:2]
    for lo, hi, name in COUNTRY_RANGES:
        if lo <= key <= hi:
            return name
    return ""


def _vds_matches(pattern: str, vin: str) -> bool:
    pattern = pattern.upper().replace("؟", "?")
    segment = vin[3:3 + len(pattern)]
    return len(segment) == len(pattern) and all(p == "?" or p == c for p, c in zip(pattern, segment))


def match_pattern(vin: str) -> VinPattern | None:
    candidates = [p for p in VinPattern.objects.filter(wmi=vin[:3], is_active=True).select_related("brand", "model", "generation", "trim", "engine")
                  if _vds_matches(p.vds, vin)]
    # Most specific wins: longest non-wildcard VDS, then the rule that resolves the deepest catalog level.
    candidates.sort(key=lambda p: (len(p.vds.replace("?", "")), bool(p.model_id), bool(p.trim_id)), reverse=True)
    return candidates[0] if candidates else None


PROVIDER_TIMEOUT = 6
CACHE_DAYS = 30


def _http_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "cars-platform", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=PROVIDER_TIMEOUT) as resp:  # noqa: S310 - fixed https endpoints only
        return json.load(resp)


def _label_map(payload) -> dict:
    """Vincario returns `decode` either as a list of {label, value} objects or as a keyed object; accept both."""
    rows = payload.get("decode", payload) if isinstance(payload, dict) else payload
    out = {}
    if isinstance(rows, dict):
        out = {str(k).strip().lower(): v for k, v in rows.items()}
    elif isinstance(rows, list):
        for r in rows:
            if isinstance(r, dict) and "label" in r:
                out.setdefault(str(r["label"]).strip().lower(), r.get("value"))
    return out


def _pick(m: dict, *names):
    """First non-empty value whose label equals, or starts with, one of the names (labels often carry units: 'engine displacement (ccm)')."""
    for n in names:
        if m.get(n) not in (None, ""):
            return m[n]
    for n in names:
        for k, v in m.items():
            if k.startswith(n) and v not in (None, ""):
                return v
    return None


def _to_int(v):
    try:
        return int(float(str(v).replace(",", ".").split()[0]))
    except (TypeError, ValueError, IndexError):
        return None


def _normalize(make, model, year, fuel, cc, transmission, country, source) -> dict | None:
    if not make:
        return None
    fuel_key = (str(fuel or "").lower())
    fuel_type = next((k for k, words in {"gasoline": ("gasoline", "petrol", "benzin"), "diesel": ("diesel",), "electric": ("electric",), "hybrid": ("hybrid",),
                                          "lpg": ("lpg",), "cng": ("cng",)}.items() if any(w in fuel_key for w in words)), "")
    t = str(transmission or "").lower()
    trans = "manual" if "manual" in t else "automatic" if "auto" in t else "cvt" if "cvt" in t else "dct" if ("dct" in t or "dual" in t) else ""
    return {"make": str(make).strip(), "model": str(model or "").strip(), "year": _to_int(year), "fuel_type": fuel_type, "capacity_cc": _to_int(cc),
            "transmission": trans, "country": str(country or "").strip(), "source": source}


def _fetch_vincario(vin: str) -> dict | None:
    """Vincario VIN Decode API v3.2: https://api.vincario.com/3.2/{key}/{control_sum}/decode/{VIN}.json
    control_sum = first 10 hex chars of SHA1("VIN|decode|API key|secret key")."""
    from common.runtime_config import rc

    key, secret = rc("vincario_api_key"), rc("vincario_secret_key")
    if not (key and secret):
        return None
    control = hashlib.sha1(f"{vin}|decode|{key}|{secret}".encode()).hexdigest()[:10]  # noqa: S324 - mandated by the provider's signing scheme
    m = _label_map(_http_json(f"https://api.vincario.com/3.2/{key}/{control}/decode/{vin}.json"))
    return _normalize(_pick(m, "make"), _pick(m, "model"), _pick(m, "model year", "year"), _pick(m, "fuel type - primary", "fuel type"),
                      _pick(m, "engine displacement (ccm)", "engine displacement"), _pick(m, "transmission"), _pick(m, "plant country", "country"), "vincario")


def _fetch_nhtsa(vin: str) -> dict | None:
    row = _http_json(f"https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/{vin}?format=json")["Results"][0]
    return _normalize(row.get("Make"), row.get("Model"), row.get("ModelYear"), row.get("FuelTypePrimary"), row.get("DisplacementCC"),
                      row.get("TransmissionStyle"), row.get("PlantCountry"), "nhtsa")


PROVIDERS = {"vincario": _fetch_vincario, "nhtsa": _fetch_nhtsa}


def external_lookup(vin: str, provider: str) -> dict | None:
    """Calls a paid/third-party decoder. Results are cached (by a hash of the VIN, never the raw VIN) so each VIN is looked up once."""
    fetch = PROVIDERS.get(provider)
    if not fetch:
        return None
    ck = f"vin-ext:{provider}:{hashlib.sha256(vin.encode()).hexdigest()}"
    hit = cache.get(ck)
    if hit is not None:
        return hit or None
    try:
        result = fetch(vin)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, IndexError):
        log.warning("External VIN lookup (%s) failed", provider)
        return None  # not cached: a transient failure must not block a retry
    cache.set(ck, result or {}, 60 * 60 * 24 * CACHE_DAYS)
    return result


def _fold(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def map_to_catalog(ext: dict) -> dict:
    """Maps an external make/model onto this platform's catalog (by English name); trim only when displacement singles one out."""
    brand = next((b for b in VehicleBrand.objects.all() if _fold(b.name_en) == _fold(ext["make"])), None)
    model = None
    if brand and ext["model"]:
        em = _fold(ext["model"])
        models = list(VehicleModel.objects.filter(brand=brand))
        model = next((m for m in models if _fold(m.name_en) == em), None) or next((m for m in models if _fold(m.name_en) and _fold(m.name_en) in em), None)
    trim = None
    if model and ext["capacity_cc"]:
        close = [t for t in VehicleTrim.objects.filter(model=model).select_related("engine") if t.engine_id and t.engine.capacity_cc
                 and abs(t.engine.capacity_cc - ext["capacity_cc"]) <= 30]
        trim = close[0] if len(close) == 1 else None
    return {"brand": brand, "model": model, "trim": trim}


def decode_vin(raw: str, use_external: bool | None = None) -> dict:
    vin = normalize_vin(raw)
    errors = []
    if len(vin) != 17:
        errors.append("شماره شاسی باید ۱۷ نویسه باشد.")
    elif not VIN_RE.match(vin):
        errors.append("شماره شاسی فقط شامل حروف انگلیسی و عدد است و حروف I، O و Q مجاز نیستند.")
    out = {"vin": vin, "valid": not errors, "errors": errors, "wmi": vin[:3], "country": country_of(vin) if len(vin) >= 2 else "", "manufacturer": "",
           "model_year": None, "check_digit_ok": None, "match": "none", "source": "", "brand": None, "model": None, "generation": None, "trim": None,
           "engine": None, "external": None, "fuel_type": "", "transmission": "", "engine_capacity_cc": None, "suggested_year": None, "trims": [], "parts_count": 0, "notes": ""}
    if errors:
        return out
    out["check_digit_ok"] = check_digit_valid(vin)
    out["model_year"] = model_year_from_vin(vin)
    out["manufacturer"] = KNOWN_WMI.get(vin[:3], "")

    pattern = match_pattern(vin)
    brand = model = trim = engine = generation = None
    if pattern:
        brand, model, trim, engine, generation = pattern.brand, pattern.model, pattern.trim, pattern.engine, pattern.generation
        out.update(source="pattern", fuel_type=pattern.fuel_type, transmission=pattern.transmission, notes=pattern.notes)
        out["manufacturer"] = brand.name
    else:
        from apps.administration.services import get_setting

        provider = get_setting("vin_provider", "local") if use_external is None else ("vincario" if use_external is True else "local")
        ext = external_lookup(vin, provider) if provider in PROVIDERS else None
        if ext:
            mapped = map_to_catalog(ext)
            brand, model, trim = mapped["brand"], mapped["model"], mapped["trim"]
            out.update(source=ext["source"], fuel_type=ext["fuel_type"], transmission=ext["transmission"], engine_capacity_cc=ext["capacity_cc"],
                       manufacturer=ext["make"], external={"make": ext["make"], "model": ext["model"], "year": ext["year"], "country": ext["country"]})
            out["country"] = ext["country"] or out["country"]
            if ext["year"]:
                out["model_year"] = ext["year"]

    if brand:
        out["brand"] = {"id": brand.id, "name": brand.name}
        out["match"] = "brand"
    if model:
        out["model"] = {"id": model.id, "name": model.name}
        out["match"] = "model"
        trims = VehicleTrim.objects.filter(model=model).select_related("engine")
        out["trims"] = [{"id": t.id, "name": t.name, "engine": t.engine.name if t.engine_id else "", "transmission": t.transmission} for t in trims]
        if not trim and trims.count() == 1:
            trim = trims.first()
        out["parts_count"] = PartSpec.objects.filter(model=model, is_active=True).count()
    if generation:
        out["generation"] = generation.id
    if trim:
        out["trim"] = {"id": trim.id, "name": trim.name}
        engine = engine or trim.engine
        out["transmission"] = out["transmission"] or trim.transmission
    if engine:
        out["engine"] = {"id": engine.id, "name": engine.name}
        out["fuel_type"] = out["fuel_type"] or engine.fuel_type
        out["engine_capacity_cc"] = out["engine_capacity_cc"] or engine.capacity_cc
    if out["model_year"]:
        iranian = "ایران" in ((brand.country if brand else "") or out["country"])
        out["suggested_year"] = out["model_year"] - 621 if iranian else out["model_year"]
    return out


def _to_gregorian(year: int) -> int:
    return year + 621 if year < 1700 else year


def specs_for_vehicle(vehicle):
    """Factory parts-list entries that apply to this vehicle (model + optional generation/trim/engine/year narrowing)."""
    year = _to_gregorian(vehicle.year) if vehicle.year else None
    out = []
    for spec in PartSpec.objects.filter(model_id=vehicle.model_id, is_active=True):
        if spec.generation_id and spec.generation_id != vehicle.generation_id:
            continue
        if spec.trim_id and spec.trim_id != vehicle.trim_id:
            continue
        if spec.engine_id and spec.engine_id != vehicle.engine_id:
            continue
        if year and ((spec.year_from and year < _to_gregorian(spec.year_from)) or (spec.year_to and year > _to_gregorian(spec.year_to))):
            continue
        out.append(spec)
    return out


def sync_parts(vehicle) -> int:
    """Registers every applicable factory part on the vehicle. Idempotent; never touches parts the user edited or added."""
    existing = set(vehicle.parts.exclude(spec__isnull=True).values_list("spec_id", flat=True))
    created = [VehiclePart(vehicle=vehicle, spec=s, category=s.category, name=s.name, oem_number=s.oem_number, quantity=s.quantity, attributes=s.spec,
                           source=VehiclePart.Source.FACTORY, is_sample=s.is_sample) for s in specs_for_vehicle(vehicle) if s.id not in existing]
    VehiclePart.objects.bulk_create(created)
    return len(created)
