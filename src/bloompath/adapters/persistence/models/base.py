from sqlalchemy.orm import DeclarativeBase

CASE_STATUSES = ("open", "on_hold", "closed", "referred_out")
ACTIVITY_TYPES = ("intake", "check_in", "home_visit", "referral", "workshop")


def in_values(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    pass
