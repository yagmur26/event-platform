import re

email_kontrol = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def gecerli_email(email: str) -> bool:
    if not email or not isinstance(email, str):
        return False
    return bool(email_kontrol.match(email.strip()))


def gecerli_sifre(sifre: str, min_length: int = 6) -> bool:
    if not sifre or not isinstance(sifre, str):
        return False
    return len(sifre.strip()) >= min_length
