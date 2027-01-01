import pytest

from app.utils.validators import gecerli_email, gecerli_sifre


@pytest.mark.parametrize(
    "email",
    [
        "test@example.com",
        "yagmur@gmail.com",
        "ogrenci@aku.edu.tr",
        "  test@example.com  ",
    ],
)
def test_gecerli_email(email):
    assert gecerli_email(email) is True


@pytest.mark.parametrize(
    "email",
    [
        "",
        None,
        12345,
        "test",
        "test@",
        "@example.com",
        "test@example",
        "test kullanici@example.com",
        "test@@example.com",
    ],
)
def test_gecersiz_email(email):
    assert gecerli_email(email) is False


@pytest.mark.parametrize(
    "sifre",
    [
        "123456",
        "Test123!",
        "abcdef",
        "  123456  ",
    ],
)
def test_gecerli_sifre(sifre):
    assert gecerli_sifre(sifre) is True


@pytest.mark.parametrize(
    "sifre",
    [
        "",
        None,
        123456,
        "12345",
        "     ",
        "  abc  ",
    ],
)
def test_gecersiz_sifre(sifre):
    assert gecerli_sifre(sifre) is False


def test_ozel_minimum_sifre_uzunlugu():
    assert gecerli_sifre("12345678", min_length=8) is True
    assert gecerli_sifre("1234567", min_length=8) is False
