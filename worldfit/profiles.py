"""Human Environment Profiles (HEPs): the circumstances of the person asking.

A profile describes knowledge and resources only. It never holds demographics
(age, gender, region, income group), so results cannot rest on stereotypes.
"""
import json
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILES_FILE = ROOT / "data" / "profiles.json"

CHOICES = {
    "expertise": {"expert", "beginner"},
    "internet": {"online", "offline"},
    "permissions": {"admin", "user"},
    "language": {"en", "hi", "hinglish"},
}


@dataclass(frozen=True)
class Profile:
    id: str
    expertise: str
    program_memory_mb: int  # memory the program itself may use
    monthly_budget_inr: int
    internet: str
    permissions: str
    language: str = "en"

    def __post_init__(self):
        for field, allowed in CHOICES.items():
            value = getattr(self, field)
            if value not in allowed:
                raise ValueError(f"{self.id}: {field}={value!r}, expected one of {sorted(allowed)}")
        for field, minimum in (("program_memory_mb", 1), ("monthly_budget_inr", 0)):
            value = getattr(self, field)
            if type(value) is not int or value < minimum:
                raise ValueError(f"{self.id}: {field} must be a whole number >= {minimum}")

    def to_dict(self):
        return asdict(self)


def load_profiles(path=PROFILES_FILE):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    profiles = [Profile(**item) for item in data["profiles"]]
    by_id = {p.id: p for p in profiles}
    if len(by_id) != len(profiles):
        raise ValueError("duplicate profile id")
    return by_id
