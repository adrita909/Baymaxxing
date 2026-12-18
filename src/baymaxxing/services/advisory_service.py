"""S3-05 general advisory and S3-06 profile-adjusted advice (FR-08).

Advice is general information only and non-diagnostic. Category names
come from domain.aqi_category (the single US-band mapping the dashboard
uses, S2-05). Sensitive profiles get a warning at a lower AQI than the
general profile; the warning levels live in the thresholds table
(seeded with the defaults below) and fall back to those defaults when
no repository is supplied. The advisory screen is public: guests get
the General profile, a logged-in user's saved profile is applied by
the GUI via ProfileService.

Constructor stays backwards compatible with the original stub:
``HealthAdvisoryService(translator)`` still works.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..data.repository import DatabaseRepository
from ..domain.aqi_category import category_for
from ..domain.models import ProfileType
from .profile_service import PROFILE_LABELS, coerce_profile_type
from .translator import Translator

# AQI at/above which this profile is specifically warned. Sensitive
# groups are warned from the US "Unhealthy for Sensitive Groups" band
# (101), the general profile from "Unhealthy" (151). Assumption: the
# exact TC text is not in the repo.
DEFAULT_THRESHOLDS: dict[ProfileType, int] = {
    ProfileType.GENERAL: 151,
    ProfileType.CHILD: 101,
    ProfileType.ELDERLY: 101,
    ProfileType.PREGNANT: 101,
    ProfileType.RESPIRATORY: 101,
    ProfileType.HEART: 101,
    ProfileType.OUTDOOR_WORKER: 101,
}

# (upper bound, category EN, category BN, advice EN, advice BN)
_BANDS = (
    (50, "Good", "ভালো",
     "Air quality is good. Outdoor activity is fine for everyone.",
     "বাতাসের মান ভালো। সবার জন্য বাইরে কার্যক্রম ঠিক আছে।"),
    (100, "Moderate", "মাঝারি",
     "Air quality is acceptable. Unusually sensitive people may "
     "consider reducing long or heavy outdoor exertion.",
     "বাতাসের মান গ্রহণযোগ্য। অস্বাভাবিকভাবে সংবেদনশীল ব্যক্তিরা দীর্ঘ বা "
     "ভারী বাইরের পরিশ্রম কমানোর কথা ভাবতে পারেন।"),
    (150, "Unhealthy for Sensitive Groups", "সংবেদনশীল গোষ্ঠীর জন্য অস্বাস্থ্যকর",
     "Sensitive groups may feel effects. Reduce long or heavy outdoor "
     "exertion and take more breaks.",
     "সংবেদনশীল গোষ্ঠী প্রভাব অনুভব করতে পারে। দীর্ঘ বা ভারী বাইরের "
     "পরিশ্রম কমান এবং বেশি বিরতি নিন।"),
    (200, "Unhealthy", "অস্বাস্থ্যকর",
     "Everyone may begin to feel effects. Reduce long or heavy outdoor "
     "exertion; sensitive groups should avoid it.",
     "সবাই প্রভাব অনুভব করতে শুরু করতে পারে। দীর্ঘ বা ভারী বাইরের পরিশ্রম "
     "কমান; সংবেদনশীল গোষ্ঠীর এটি এড়ানো উচিত।"),
    (300, "Very Unhealthy", "খুবই অস্বাস্থ্যকর",
     "Health alert: avoid long or heavy outdoor exertion. Sensitive "
     "groups should stay indoors as much as possible.",
     "স্বাস্থ্য সতর্কতা: দীর্ঘ বা ভারী বাইরের পরিশ্রম এড়ান। সংবেদনশীল "
     "গোষ্ঠীর যতটা সম্ভব ঘরে থাকা উচিত।"),
    (500, "Hazardous", "বিপজ্জনক",
     "Emergency conditions: avoid all outdoor exertion and keep "
     "windows closed.",
     "জরুরি অবস্থা: সব ধরনের বাইরের পরিশ্রম এড়ান এবং জানালা বন্ধ রাখুন।"),
)

_PROFILE_NOTES: dict[ProfileType, tuple[str, str]] = {
    ProfileType.GENERAL: ("", ""),
    ProfileType.CHILD: (
        "Children breathe faster and their lungs are still developing, "
        "so keep outdoor play shorter when AQI is high.",
        "শিশুরা দ্রুত শ্বাস নেয় এবং তাদের ফুসফুস এখনও বিকাশমান, তাই AQI "
        "বেশি থাকলে বাইরে খেলার সময় কম রাখুন।"),
    ProfileType.ELDERLY: (
        "Older adults may be affected sooner; prefer indoor activity "
        "and rest if you feel breathless.",
        "বয়স্করা আগে প্রভাবিত হতে পারেন; ঘরের ভিতরে কার্যক্রম পছন্দ করুন "
        "এবং শ্বাসকষ্ট অনুভব করলে বিশ্রাম নিন।"),
    ProfileType.PREGNANT: (
        "During pregnancy, reducing exposure to polluted air is "
        "especially worthwhile; prefer indoor exercise on high-AQI days.",
        "গর্ভাবস্থায় দূষিত বাতাসের সংস্পর্শ কমানো বিশেষভাবে গুরুত্বপূর্ণ; "
        "বেশি AQI-এর দিনে ঘরের ভিতরে ব্যায়াম পছন্দ করুন।"),
    ProfileType.RESPIRATORY: (
        "With asthma or another respiratory condition, keep your usual "
        "medication with you and avoid outdoor exertion when AQI is high.",
        "হাঁপানি বা অন্য শ্বাসযন্ত্রের সমস্যা থাকলে আপনার নিয়মিত ওষুধ সঙ্গে "
        "রাখুন এবং AQI বেশি থাকলে বাইরে পরিশ্রম এড়ান।"),
    ProfileType.HEART: (
        "With a heart condition, avoid heavy outdoor exertion when AQI "
        "is high and stop if you feel chest discomfort.",
        "হৃদরোগ থাকলে AQI বেশি থাকলে ভারী বাইরের পরিশ্রম এড়ান এবং বুকে "
        "অস্বস্তি অনুভব করলে থামুন।"),
    ProfileType.OUTDOOR_WORKER: (
        "If you work outdoors, take regular breaks away from traffic, "
        "and consider a well-fitting mask on high-AQI days.",
        "বাইরে কাজ করলে যানবাহন থেকে দূরে নিয়মিত বিরতি নিন এবং বেশি "
        "AQI-এর দিনে ভালোভাবে ফিট করা মাস্ক বিবেচনা করুন।"),
}

# OPT-01: the advice_rules table is seeded with these defaults (one row
# per AQI category x profile). An admin edit replaces the band advice
# for that profile; the per-profile note above is still appended.
ADVICE_CATEGORIES: tuple[str, ...] = tuple(band[1] for band in _BANDS)


def default_advice_rule(category: str,
                        profile_type: ProfileType) -> tuple[str, str]:
    """Default (message_en, message_bn) for one category/profile."""
    for _upper, name_en, _name_bn, advice_en, advice_bn in _BANDS:
        if name_en == category:
            return advice_en, advice_bn
    raise AdvisoryError(f"Unknown AQI category: {category}")


_PROFILE_LABELS_BN: dict[ProfileType, str] = {
    ProfileType.GENERAL: "সাধারণ",
    ProfileType.CHILD: "শিশু",
    ProfileType.ELDERLY: "বয়স্ক",
    ProfileType.PREGNANT: "গর্ভবতী",
    ProfileType.RESPIRATORY: "হাঁপানি / শ্বাসযন্ত্র",
    ProfileType.HEART: "হৃদরোগ",
    ProfileType.OUTDOOR_WORKER: "বাইরে কর্মরত",
}

_DISCLAIMER = {
    "en": "This is general information, not medical advice or a diagnosis. "
          "If you feel unwell, seek medical care.",
    "bn": "এটি সাধারণ তথ্য, চিকিৎসা পরামর্শ বা রোগ নির্ণয় নয়। অসুস্থ "
          "অনুভব করলে চিকিৎসা সেবা নিন।",
}


class AdvisoryError(ValueError):
    """User-facing advisory failure."""


def category_for_aqi(aqi: int, language: str = "en") -> str:
    """US AQI category name for a value in 0-500 (EN or BN)."""
    category = category_for(_validate_aqi(aqi))
    if language != "bn":
        return category
    return next(name_bn for _u, name_en, name_bn, _e, _b in _BANDS
                if name_en == category)


def _validate_aqi(aqi: int) -> int:
    if isinstance(aqi, bool) or not isinstance(aqi, int) or not 0 <= aqi <= 500:
        raise AdvisoryError("AQI must be a whole number between 0 and 500.")
    return aqi


class HealthAdvisoryService:
    def __init__(
        self,
        translator: Translator | None = None,
        repository: DatabaseRepository | None = None,
    ) -> None:
        self._translator = translator
        self._repository = repository
        if repository is not None:
            for profile_type, warning_aqi in DEFAULT_THRESHOLDS.items():
                repository.seed_threshold(profile_type, warning_aqi)
            # OPT-01: seed advice rules (never overwrites admin edits).
            for category in ADVICE_CATEGORIES:
                for profile_type in ProfileType:
                    en, bn = default_advice_rule(category, profile_type)
                    repository.seed_advice_rule(category, profile_type, en, bn)

    def threshold_for(self, profile_type: ProfileType | str) -> int:
        profile_type = coerce_profile_type(profile_type)
        if self._repository is not None:
            stored = self._repository.get_threshold(profile_type)
            if stored is not None:
                return stored
        return DEFAULT_THRESHOLDS[profile_type]

    def is_warning(self, aqi: int, profile_type: ProfileType | str) -> bool:
        """True when the AQI reaches this profile's warning level."""
        return _validate_aqi(aqi) >= self.threshold_for(profile_type)

    def advise(
        self,
        aqi: int,
        profile_type: ProfileType | str = ProfileType.GENERAL,
        language: str = "en",
    ) -> str:
        _validate_aqi(aqi)
        profile_type = coerce_profile_type(profile_type)
        language = "bn" if str(language).lower().startswith("bn") else "en"
        bn = language == "bn"

        category_name = category_for(aqi)
        for _upper, name_en, name_bn, advice_en, advice_bn in _BANDS:
            if name_en == category_name:
                category, advice = (name_bn, advice_bn) if bn else (name_en, advice_en)
                break
        # OPT-01: an admin-edited advice rule overrides the band text.
        if self._repository is not None:
            rule = self._repository.get_advice_rule(category_name, profile_type)
            if rule is not None:
                advice = rule[1] if bn else rule[0]

        label = _PROFILE_LABELS_BN[profile_type] if bn else PROFILE_LABELS[profile_type]
        lines = [
            (f"AQI {aqi} — {category} ({label} প্রোফাইল)" if bn
             else f"AQI {aqi} - {category} ({label} profile)"),
            advice,
        ]
        note = _PROFILE_NOTES[profile_type][1 if bn else 0]
        if note:
            lines.append(note)
        threshold = self.threshold_for(profile_type)
        if aqi >= threshold:
            lines.append(
                f"সতর্কতা: এই AQI আপনার প্রোফাইলের সতর্কতার মাত্রা "
                f"({threshold})-এ পৌঁছেছে বা অতিক্রম করেছে।"
                if bn else
                f"Warning: this AQI is at or above the warning level "
                f"({threshold}) for your profile."
            )
        lines.append(_DISCLAIMER[language])
        return "\n".join(lines)

    def general_guidance(self, aqi: int, language: str = "en"):
        """S3-05 guidance honouring an admin-edited General rule."""
        result = general_advisory(aqi, language)
        if self._repository is not None:
            rule = self._repository.get_advice_rule(
                category_for(_validate_aqi(aqi)), ProfileType.GENERAL)
            if rule is not None:
                from dataclasses import replace
                bn = str(language).lower().startswith("bn")
                result = replace(result, advice=rule[1] if bn else rule[0])
        return result


# S3-05: general (not profile-specific) guidance with local context.
# One entry per AQI band: (tips EN, tips BN).
_GENERAL_TIPS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "Good": (
        ("A good day for a morning walk or cycling.",
         "Open windows to air out rooms."),
        ("সকালের হাঁটা বা সাইকেল চালানোর জন্য ভালো দিন।",
         "ঘরে বাতাস চলাচলের জন্য জানালা খুলুন।")),
    "Moderate": (
        ("Most people can carry on as usual.",
         "Near busy roads, prefer a less crowded route."),
        ("বেশিরভাগ মানুষ স্বাভাবিক কাজ চালিয়ে যেতে পারেন।",
         "ব্যস্ত রাস্তার কাছে কম ভিড়ের পথ বেছে নিন।")),
    "Unhealthy for Sensitive Groups": (
        ("Sensitive people should shorten long rickshaw or walking trips "
         "in heavy traffic.",
         "Keep windows closed during peak traffic hours."),
        ("সংবেদনশীল ব্যক্তিদের ভারী যানজটে দীর্ঘ রিকশা বা হাঁটার যাত্রা "
         "কম করা উচিত।",
         "যানজটের ব্যস্ত সময়ে জানালা বন্ধ রাখুন।")),
    "Unhealthy": (
        ("Reduce long outdoor exertion; move exercise indoors.",
         "Avoid lingering near construction dust and brick kilns.",
         "A well-fitting mask can help on unavoidable trips."),
        ("দীর্ঘ বাইরের পরিশ্রম কমান; ব্যায়াম ঘরের ভিতরে করুন।",
         "নির্মাণ ধুলো ও ইটভাটার কাছে দীর্ঘক্ষণ থাকা এড়ান।",
         "অপরিহার্য যাত্রায় ভালোভাবে ফিট করা মাস্ক সাহায্য করতে পারে।")),
    "Very Unhealthy": (
        ("Avoid outdoor exertion; keep children from playing outside.",
         "Keep windows closed and avoid mosquito coils indoors, which "
         "add smoke."),
        ("বাইরের পরিশ্রম এড়ান; শিশুদের বাইরে খেলতে দেবেন না।",
         "জানালা বন্ধ রাখুন এবং ঘরে মশার কয়েল এড়ান, যা ধোঁয়া বাড়ায়।")),
    "Hazardous": (
        ("Stay indoors as much as possible and keep windows closed.",
         "Postpone non-essential travel until air improves."),
        ("যতটা সম্ভব ঘরে থাকুন এবং জানালা বন্ধ রাখুন।",
         "বাতাসের মান উন্নত না হওয়া পর্যন্ত অপ্রয়োজনীয় যাত্রা স্থগিত করুন।")),
}


@dataclass(frozen=True)
class GeneralAdvisory:
    """S3-05: general guidance for one AQI value, in one language."""
    aqi: int
    category: str
    advice: str
    tips: tuple[str, ...]
    disclaimer: str


def general_advisory(aqi: int, language: str = "en") -> GeneralAdvisory:
    """General AQI health guidance (S3-05), Bangla or English.

    Applies to everyone; S3-06 profile notes are added separately by
    HealthAdvisoryService.advise(). Non-diagnostic general information.
    """
    _validate_aqi(aqi)
    language = "bn" if str(language).lower().startswith("bn") else "en"
    bn = language == "bn"
    category_name = category_for(aqi)
    for _upper, name_en, name_bn, advice_en, advice_bn in _BANDS:
        if name_en == category_name:
            category = name_bn if bn else name_en
            advice = advice_bn if bn else advice_en
            break
    tips = _GENERAL_TIPS[category_name][1 if bn else 0]
    return GeneralAdvisory(aqi=aqi, category=category, advice=advice,
                           tips=tips, disclaimer=_DISCLAIMER[language])
