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
        "Test123!",
        "Parola123!",
        "Yagmur2027*",
        "Fatma1234?",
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
        "123456",
        "abcdef",
        "  123456  ",
        "12345678",
        "Test1234",
        "test1234!",
        "TEST1234!",
        "TestTest!",
        "Test1!",
    ],
)
def test_gecersiz_sifre(sifre):
    assert gecerli_sifre(sifre) is False


def test_ozel_minimum_sifre_uzunlugu():
    assert gecerli_sifre("Abcdefgh1!", min_length=10) is True
    assert gecerli_sifre("Abcdefg1!", min_length=10) is False
