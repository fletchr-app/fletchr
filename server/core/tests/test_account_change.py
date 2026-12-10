import re
from datetime import timedelta

from django.utils import timezone

from core.models import EmailChange, RotatedRefresh, User
from core.tokens import ROTATION_GRACE

OLD = "correct-horse-battery"
NEW = "a-better-password-9"


def sign_in(client_for, email, password):
    return client_for().post("/api/token/", {"email": email, "password": password})


def password(client, **body):
    return client.post("/api/me/password/", {"current_password": OLD, "new_password": NEW, **body}, format="json")


def email(client, **body):
    return client.post("/api/me/email/", {"current_password": OLD, "new_email": "new@x.test", **body}, format="json")


# --- password -------------------------------------------------------------------------------------


def test_a_new_password_replaces_the_old_one(client_for, make_user):
    make_user("me@x.test")
    first = sign_in(client_for, "me@x.test", OLD).data
    res = password(client_for(User.objects.get(email="me@x.test")))
    assert res.status_code == 200 and {"access", "refresh"} <= set(res.data)
    assert sign_in(client_for, "me@x.test", OLD).status_code == 401
    assert sign_in(client_for, "me@x.test", NEW).status_code == 200
    # this session continues with the new tokens
    assert client_for().post("/api/token/refresh/", {"refresh": res.data["refresh"]}).status_code == 200
    # and every earlier session is signed out
    assert client_for().post("/api/token/refresh/", {"refresh": first["refresh"]}).status_code == 401


def test_the_current_password_is_needed(client_for, make_user):
    user = make_user("me@x.test")
    res = password(client_for(user), current_password="not-it")
    assert res.status_code == 400 and "current_password" in res.data
    assert sign_in(client_for, "me@x.test", OLD).status_code == 200


def test_a_weak_or_unchanged_password_is_refused(client_for, make_user):
    user = make_user("me@x.test")
    client = client_for(user)
    for weak in ["short", "12345678901", "me@x.test"]:
        res = password(client, new_password=weak)
        assert res.status_code == 400 and "new_password" in res.data, weak
    res = password(client, new_password=OLD)
    assert res.status_code == 400 and "different" in str(res.data)
    assert sign_in(client_for, "me@x.test", OLD).status_code == 200


def test_changing_the_password_needs_a_login_and_is_limited(client_for, make_user):
    assert password(client_for()).status_code == 401
    client = client_for(make_user("me@x.test"))
    codes = [password(client, current_password="wrong").status_code for _ in range(6)]
    assert codes == [400] * 5 + [429]


# --- email ----------------------------------------------------------------------------------------


def code_in(mail):
    return re.search(r"[A-Z0-9]{4}-[A-Z0-9]{4}", mail.body).group(0)


def test_a_new_address_becomes_the_login_once_its_code_is_typed(client_for, make_user, mailoutbox):
    user = make_user("me@x.test")
    res = email(client_for(user), new_email="  New@X.test ")
    assert res.status_code == 202 and res.data["email"] == "me@x.test" and res.data["pending_email"] == "new@x.test"
    assert sign_in(client_for, "new@x.test", OLD).status_code == 401  # not yet
    assert mailoutbox[-1].to == ["new@x.test"]
    res = client_for(user).post("/api/me/email/confirm/", {"code": code_in(mailoutbox[-1])}, format="json")
    assert res.status_code == 200 and res.data["email"] == "new@x.test" and res.data["pending_email"] is None
    assert sign_in(client_for, "new@x.test", OLD).status_code == 200
    assert sign_in(client_for, "me@x.test", OLD).status_code == 401
    assert mailoutbox[-1].to == ["me@x.test"] and "new@x.test" in mailoutbox[-1].body  # the notice to the old address


def test_the_new_name_password_works_too(client_for, make_user, mailoutbox):
    user = make_user("me@x.test")
    res = client_for(user).post("/api/me/email/", {"password": OLD, "new_email": "new@x.test"}, format="json")
    assert res.status_code == 202


def test_a_wrong_or_old_code_changes_nothing(client_for, make_user, mailoutbox):
    user = make_user("me@x.test")
    c = client_for(user)
    email(c)
    code = code_in(mailoutbox[-1])
    for _ in range(5):
        assert c.post("/api/me/email/confirm/", {"code": "AAAA-AAAA"}, format="json").status_code == 400
    assert c.post("/api/me/email/confirm/", {"code": code}, format="json").status_code == 400  # five wrong tries kill it
    assert User.objects.get(pk=user.pk).email == "me@x.test"
    email(c, new_email="other@x.test")
    EmailChange.objects.update(created_at=timezone.now() - timedelta(hours=2))
    assert c.post("/api/me/email/confirm/", {"code": code_in(mailoutbox[-1])}, format="json").status_code == 400


def test_an_address_taken_meanwhile_is_refused(client_for, make_user, mailoutbox):
    user = make_user("me@x.test")
    c = client_for(user)
    email(c)
    make_user("new@x.test")
    res = c.post("/api/me/email/confirm/", {"code": code_in(mailoutbox[-1])}, format="json")
    assert res.status_code == 400 and "not available" in str(res.data)
    assert User.objects.get(pk=user.pk).email == "me@x.test"


def test_three_requests_an_hour(client_for, make_user, mailoutbox):
    c = client_for(make_user("me@x.test"))
    assert [email(c, new_email=f"n{i}@x.test").status_code for i in range(4)] == [202, 202, 202, 400]
    assert len(mailoutbox) == 3


def test_the_address_must_be_free_valid_and_confirmed_with_the_password(client_for, make_user):
    user = make_user("me@x.test")
    make_user("taken@x.test")
    client = client_for(user)
    for taken in ["taken@x.test", "TAKEN@x.test"]:
        res = email(client, new_email=taken)
        assert res.status_code == 400 and "not available" in str(res.data), taken
    assert email(client, new_email="not-an-address").status_code == 400
    assert email(client, current_password="wrong").status_code == 400
    assert User.objects.get(pk=user.pk).email == "me@x.test"


def test_keeping_the_same_address_is_fine_and_changes_need_a_login(client_for, make_user):
    user = make_user("me@x.test")
    assert email(client_for(user), new_email="me@x.test").status_code == 200
    assert email(client_for()).status_code == 401


# --- a refresh whose answer got lost ---------------------------------------------------------------


def test_a_rotated_refresh_token_works_once_more_for_a_short_while(client_for, make_user):
    make_user("me@x.test")
    first = sign_in(client_for, "me@x.test", OLD).data
    assert client_for().post("/api/token/refresh/", {"refresh": first["refresh"]}).status_code == 200
    # the phone never got the answer and asks again with the same token
    assert client_for().post("/api/token/refresh/", {"refresh": first["refresh"]}).status_code == 200


def test_a_rotated_refresh_token_is_dead_after_the_grace(client_for, make_user):
    make_user("me@x.test")
    first = sign_in(client_for, "me@x.test", OLD).data
    assert client_for().post("/api/token/refresh/", {"refresh": first["refresh"]}).status_code == 200
    RotatedRefresh.objects.update(rotated_at=timezone.now() - ROTATION_GRACE - timedelta(seconds=1))
    assert client_for().post("/api/token/refresh/", {"refresh": first["refresh"]}).status_code == 401


def test_the_grace_is_not_stretched_by_asking_again(client_for, make_user):
    make_user("me@x.test")
    first = sign_in(client_for, "me@x.test", OLD).data
    client_for().post("/api/token/refresh/", {"refresh": first["refresh"]})
    RotatedRefresh.objects.update(rotated_at=timezone.now() - ROTATION_GRACE + timedelta(seconds=5))
    assert client_for().post("/api/token/refresh/", {"refresh": first["refresh"]}).status_code == 200
    assert RotatedRefresh.objects.count() == 1 and RotatedRefresh.objects.get().rotated_at < timezone.now() - ROTATION_GRACE + timedelta(seconds=10)


def test_a_new_password_also_ends_the_grace_of_a_just_rotated_token(client_for, make_user):
    user = make_user("me@x.test")
    first = sign_in(client_for, "me@x.test", OLD).data
    assert client_for().post("/api/token/refresh/", {"refresh": first["refresh"]}).status_code == 200
    assert password(client_for(User.objects.get(pk=user.pk))).status_code == 200
    assert client_for().post("/api/token/refresh/", {"refresh": first["refresh"]}).status_code == 401


def test_a_signed_out_token_does_not_get_the_grace(client_for, make_user):
    make_user("me@x.test")
    first = sign_in(client_for, "me@x.test", OLD).data
    assert client_for().post("/api/token/blacklist/", {"refresh": first["refresh"]}).status_code == 200
    assert client_for().post("/api/token/refresh/", {"refresh": first["refresh"]}).status_code == 401
