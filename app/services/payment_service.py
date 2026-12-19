from datetime import datetime


def kart_numarasi_temizle(card_number: str) -> str:
    return "".join(ch for ch in (card_number or "") if ch.isdigit())


def luhn_kontrol(digits: str) -> bool:
    if not digits.isdigit() or len(digits) != 16:
        return False

    toplam = 0
    for idx, ch in enumerate(reversed(digits)):
        rakam = int(ch)
        if idx % 2 == 1:
            rakam = rakam * 2
            if rakam > 9:
                rakam -= 9
        toplam = toplam + rakam
    return toplam % 10 == 0


def kart_bilgisi_dogrula(
    card_holder: str,
    card_number: str,
    expiry_month: str,
    expiry_year: str,
    cvv: str,
    reference_date: datetime | None = None,
) -> tuple[bool, str]:
    holder = (card_holder or "").strip()
    if len(holder) < 3 or " " not in holder:
        return False, "Kart üzerindeki ad ve soyadı eksiksiz giriniz."

    digits = kart_numarasi_temizle(card_number)
    if len(digits) != 16:
        return False, "Kart numarası 16 haneli olmalıdır."

    if not luhn_kontrol(digits):
        return False, "Geçersiz kart numarası girdiniz."

    try:
        ay = int(expiry_month)
        yil = int(expiry_year)

    except (TypeError, ValueError):
        return False, "Son kullanma tarihi geçersiz."

    if ay < 1 or ay > 12:
        return False, "Son kullanma ayı 01 - 12 arasında olmalıdır."
    if yil < 100:
        yil = yil + 2000
    now = reference_date or datetime.now()
    if (yil, ay) < (now.year, now.month):
        return False, "Kartınızın son kullanma tarihi dolmuştur."

    cvv_clean = (cvv or "").strip()
    if not cvv_clean.isdigit() or len(cvv_clean) != 3:
        return False, "CVV 3 haneli olmalıdır."

    return True, "Kart bilgileri doğrulandı."


def odeme_islemi_yap(
    amount: float,
    card_holder: str = "",
    card_number: str = "",
    expiry_month: str = "",
    expiry_year: str = "",
    cvv: str = "",
    reference_date: datetime | None = None,
) -> tuple[bool, str]:
    if amount is None or amount <= 0:
        return True, " Ücretsiz etlinlik kaydı onaylandı."

    gecerli, mesaj = kart_bilgisi_dogrula(
        card_holder=card_holder,
        card_number=card_number,
        expiry_month=expiry_month,
        expiry_year=expiry_year,
        cvv=cvv,
        reference_date=reference_date,
    )
    if not gecerli:
        return False, mesaj

    son_dort = kart_numarasi_temizle(card_number)[-4:]
    return True, f"{son_dort} numaralı karttan {amount:.2f} TL ödeme başarıyla alındı."
