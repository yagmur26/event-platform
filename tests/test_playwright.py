from playwright.sync_api import expect, sync_playwright

ADRES = "http://127.0.0.1:5000"


def test_basarili_giris():
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        sayfa = tarayici.new_page()

        sayfa.goto(ADRES + "/auth/")

        sayfa.get_by_label("E-posta").fill("playwright@example.com")
        sayfa.get_by_label("Parola", exact=True).fill("Test1234!")
        sayfa.get_by_role("button", name="Giriş Yap", exact=True).click()

        expect(sayfa).to_have_url(ADRES + "/")

        sayfa.goto(ADRES + "/user/dashboard")
        expect(sayfa).to_have_url(ADRES + "/user/dashboard")

        tarayici.close()


def test_hatali_giris():
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        sayfa = tarayici.new_page()

        sayfa.goto(ADRES + "/auth/")

        sayfa.get_by_label("E-posta").fill("playwright@example.com")
        sayfa.get_by_label("Parola", exact=True).fill("Yanlis123!")
        sayfa.get_by_role("button", name="Giriş Yap", exact=True).click()

        expect(sayfa.get_by_text("E-posta veya parola hatalı.")).to_be_visible()

        tarayici.close()
