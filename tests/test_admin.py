from datetime import datetime

from flask_login import login_user

from app.extensions import db
from app.models.category import Category
from app.models.event import Event
from app.models.registration import Registration
from app.models.user import User


def _login_user(client, email, is_admin=False):
    user = User(
        full_name="Test Kullanıcısı",
        email=email,
        role="admin" if is_admin else "user",
    )
    user.set_password("Test1234!")
    db.session.add(user)
    db.session.commit()

    with client.application.test_request_context():
        login_user(user)
        with client.session_transaction() as sess:
            from flask import session

            sess.update(dict(session))

    return user


def test_admin_requires_admin_role(
    client,
):  ## giriş yapamamış veya normal kullanıcıların admin sayfasına erişimlerinin testi
    protected_routes = ["/admin/", "/admin/events", "/admin/categories", "/admin/users"]

    for route in protected_routes:
        res_anon = client.get(route)
        assert res_anon.status_code == 403

    _login_user(client, "normal@example.com", is_admin=False)
    for route in protected_routes:
        res_normal = client.get(route)
        assert res_normal.status_code == 403


def test_admin_dashboard_and_categories_crud(
    client,
):  ##admin yönetim paneline erişim-kategori ekleyebilme - kategori silme
    _login_user(client, "admin@example.com", is_admin=True)

    res_dash = client.get("/admin/")  ##admin dashboard'a erişim var mı ?
    assert res_dash.status_code == 200
    assert "Genel Bakış" in res_dash.get_data(as_text=True)

    assert client.get("/admin/categories").status_code == 200

    res_add = client.post(
        "/admin/categories", data={"name": "Stand-up"}, follow_redirects=True
    )
    assert res_add.status_code == 200
    assert "Stand-up" in res_add.get_data(as_text=True)

    cat = Category.query.filter_by(
        name="Stand-up"
    ).first()  ##eklediğimiz kategori veri tabanına eklenmiş mi gerçekten?
    assert cat is not None

    res_del = client.post(
        f"/admin/categories/delete/{cat.id}", follow_redirects=True
    )  ##kategoriyi silme
    assert res_del.status_code == 200
    assert Category.query.filter_by(name="Stand-up").first() is None


def test_admin_categories_edge_cases(client):
    _login_user(client, "admin_cat_edge@example.com", is_admin=True)

    ##Boş kategori adı kabul edilmemeli
    res_empty = client.post(
        "/admin/categories", data={"name": "  "}, follow_redirects=True
    )
    assert res_empty.status_code == 200
    assert "Kategori adı boş olamaz." in res_empty.get_data(as_text=True)
    assert Category.query.count() == 0

    ## Aynı isimle ikinci kategorinin eklenememe durumu
    client.post("/admin/categories", data={"name": "Tiyatro"}, follow_redirects=True)
    res_dup = client.post(
        "/admin/categories", data={"name": "Tiyatro"}, follow_redirects=True
    )
    assert res_dup.status_code == 200
    assert "Bu kategori zaten mevcut." in res_dup.get_data(as_text=True)
    assert Category.query.count() == 1

    ## olmayan kategoriyi silmede hata alma
    res_missing = client.post("/admin/categories/delete/9999", follow_redirects=True)
    assert res_missing.status_code == 200


def test_admin_events_create_and_delete(client):
    _login_user(client, "admin2@example.com", is_admin=True)
    cat = Category(name="Konser")
    db.session.add(cat)  ##kaydedeceğimiz nesneyi oturuma ekler.
    db.session.commit()  ##değişiklikleri veritabanına işler.

    assert client.get("/admin/events").status_code == 200

    res_invalid = client.post(
        "/admin/events", data={"title": ""}, follow_redirects=True
    )
    assert res_invalid.status_code == 200
    assert (
        Event.query.count() == 0
    )  ##eksik veri gönderdik gerçekten kaydedilmediğini test ediyoruz

    res_create = client.post(
        "/admin/events",
        data={
            "title": "Jazz Akşamı",
            "location": "Kadıköy Sahne",
            "date": "2027-05-15T20:00",
            "price": "300",
            "capacity": "120",
            "category_id": cat.id,
            "description": "Canlı caz performansı",
            "image_url": "https://example.com/caz-muzik.jpg",
        },
        follow_redirects=True,
    )

    assert res_create.status_code == 200  ##yeni etkinlik oluşturmada 200 yanıtını aldık
    event = Event.query.filter_by(
        title="Jazz Akşamı"
    ).first()  ##jazz akşamı etkinilğini arıyoruz ve event'e kaydedeceğiz
    assert event is not None  ## etkinlikten True yanıtını almamız gerekli
    assert event.location == "Kadıköy Sahne"
    assert event.price == 300.0
    assert event.capacity == 120
    assert event.is_published is True

    ##olmayan etkinlik silme isteği başarılı olmalı
    res_missing = client.post("/admin/events/delete/9999", follow_redirects=True)
    assert res_missing.status_code == 200

    res_del = client.post(f"/admin/events/delete/{event.id}", follow_redirects=True)
    assert res_del.status_code == 200
    assert (
        Event.query.filter_by(title="Jazz Akşamı").first() is None
    )  ## jazz akşamı etkinliğini sildik artık bulamayız onu


def test_admin_toggle_user_status(
    client,
):  ##adminin başka kullanıcını aktif pasif durumunu değiştirmesi
    admin = _login_user(client, "admin3@example.com", is_admin=True)
    target = User(full_name="Normal Üye", email="uye@example.com", role="user")
    target.set_password("Test1234!")
    db.session.add(target)
    db.session.commit()

    ##kullanıcı listeleme sayafası çalışıyor mu?
    res_list = client.get("/admin/users")
    assert res_list.status_code == 200
    assert "Normal Üye" in res_list.get_data(as_text=True)

    initial_status = target.is_active  ##başlangıçtaki aktfilik durumunu alıyoruz
    res = client.post(f"/admin/users/toggle/{target.id}", follow_redirects=True)
    assert res.status_code == 200

    db.session.refresh(target)
    assert target.is_active is (
        not initial_status
    )  ## başlangıçtaki değerin tersi olmalı yanıt

    ##admin kendi hesabını pasif yapmaması gerekli
    client.post(f"/admin/users/toggle/{admin.id}", follow_redirects=True)
    db.session.refresh(admin)
    assert admin.is_active is True

    ## olmayan kullanıcının ID'si hata vermemeli
    res_missing = client.post("/admin/users/toggle/9999", follow_redirects=True)
    assert res_missing.status_code == 200


def test_admin_edit_and_toggle_publish_event(
    client,
):  ##adminin etkinlik düzenleyebilmesi yayın taslak durumunu değiştirmesi
    _login_user(client, "admin_edit@example.com", is_admin=True)
    cat = Category(name="Konser")
    db.session.add(cat)
    db.session.commit()

    client.post(
        "/admin/events",
        data={
            "title": "Eski Başlık",
            "location": "Ankara",
            "date": "2027-06-01T19:00",
            "price": "150",
            "capacity": "80",
            "category_id": cat.id,
            "description": "İlk açıklama",
        },
        follow_redirects=True,
    )
    event = Event.query.filter_by(title="Eski Başlık").first()

    ##düzenleme sayfası açılıyor mu , olmayan ID ye gidiyor mu?
    assert client.get(f"/admin/events/edit/{event.id}").status_code == 200
    assert (
        client.get("/admin/events/edit/9999", follow_redirects=True).status_code == 200
    )

    ##eksik veri olunc güncelleme olmamalı
    res_bad = client.post(
        f"/admin/events/edit/{event.id}",
        data={"title": "", "location": "İzmir", "date": "2027-06-10T21:00"},
        follow_redirects=True,
    )
    assert res_bad.status_code == 200

    ## doğru güncelleme
    res_edit = client.post(
        f"/admin/events/edit/{event.id}",
        data={
            "title": "Güncel Başlık",
            "location": "İzmir",
            "date": "2027-06-10T21:00",
            "price": "220",
            "capacity": "100",
            "category_id": cat.id,
            "description": "Güncel Açıklama",
        },
        follow_redirects=True,
    )

    assert res_edit.status_code == 200
    db.session.refresh(event)
    assert event.title == "Güncel Başlık"
    assert event.location == "İzmir"
    assert event.price == 220.0
    assert event.is_published is False

    ##yayın durumunu değiştirme testi
    client.post(f"/admin/events/toggle-publish/{event.id}", follow_redirects=True)
    db.session.refresh(event)
    assert event.is_published is True


def test_admin_prevent_deleting_category_with_events(client):
    _login_user(client, "admin_cat_protect@example.com", is_admin=True)
    cat = Category(name="Dolu Kategori")
    db.session.add(cat)
    db.session.commit()

    client.post(
        "/admin/events",
        data={
            "title": "Kategori Etkinliği",
            "location": "Bursa",
            "date": "2027-07-01T20:00",
            "price": "100",
            "capacity": "50",
            "category_id": cat.id,
            "description": "Test",
        },
        follow_redirects=True,
    )

    res = client.post(f"/admin/categories/delete/{cat.id}", follow_redirects=True)
    assert res.status_code == 200
    assert "silinemez" in res.get_data(as_text=True)
    assert Category.query.filter_by(name="Dolu Kategori").first() is not None


def test_admin_participants_list_and_cancel(
    client,
):  ##admin katılımcıları listeleyip bilet iptal edebildiğinin testi
    admin = _login_user(client, "admin_part@example.com", is_admin=True)
    cat = Category(name="Seminer")
    db.session.add(cat)
    db.session.commit()

    ev = Event(
        title="Yazılım Zirvesi",
        description="Zirve Açıklaması",
        location="İstanbul",
        event_date=datetime(2027, 8, 1, 10, 0),
        price=0,
        capacity=200,
        category_id=cat.id,
        is_published=True,
    )

    db.session.add(ev)
    db.session.flush()

    reg = Registration(user_id=admin.id, event_id=ev.id, status="confirmed")
    db.session.add(reg)
    db.session.commit()

    assert client.get("/admin/participants").status_code == 200
    client.post(f"/admin/participants/cancel/{reg.id}", follow_redirects=True)
    db.session.refresh(reg)
    assert reg.status == "cancelled"
