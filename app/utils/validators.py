import re

email_kontrol = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def gecerli_email(email: str) -> bool:
    if not email or not isinstance(email, str):
        return False

    return bool(email_kontrol.match(email.strip()))


def gecerli_sifre(sifre: str, min_length: int = 8) -> bool:
    if not sifre or not isinstance(sifre, str):
        return False

    if len(sifre) < min_length:
        return False

    if not any(karakter.isupper() for karakter in sifre):
        return False

    if not any(karakter.islower() for karakter in sifre):
        return False

    if not any(karakter.isdigit() for karakter in sifre):
        return False

    return any(not karakter.isalnum() and not karakter.isspace() for karakter in sifre)


def gecerli_telefon(telefon):
    if not isinstance(telefon, str):
        return False

    return bool(re.fullmatch(r"05[0-9]{9}", telefon))
