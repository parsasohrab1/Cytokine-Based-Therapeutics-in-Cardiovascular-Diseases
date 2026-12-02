"""ORCID check digit, ISO 7064 Mod 11-2."""


def canonical(value: str) -> str:
    raw = (value or "").strip().upper().replace(" ", "")
    return raw


def digits_of(value: str) -> str:
    compact = canonical(value).replace("-", "")
    return compact


def check_digit(base15: str) -> str:
    total = 0
    for char in base15:
        total = (total + int(char)) * 2
    result = (12 - (total % 11)) % 11
    return "X" if result == 10 else str(result)


def is_valid(value: str) -> bool:
    compact = digits_of(value)
    if len(compact) != 16:
        return False
    if not compact[:15].isdigit():
        return False
    if compact[15] not in "0123456789X":
        return False
    return compact[15] == check_digit(compact[:15])


def format_orcid(base15: str) -> str:
    full = base15 + check_digit(base15)
    return f"{full[0:4]}-{full[4:8]}-{full[8:12]}-{full[12:16]}"
