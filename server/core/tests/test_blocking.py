"""Removing friends and blocking. specs/design/blocking.md"""

import pytest

from core.models import Block, Friendship
from core.tests.test_friends import befriend, found, session, show
from core.tests.test_one_profile import gear_level
from core.transfer import transfer_account
from equipment.tests.test_equipment import BOW
from privacy.tests.test_media import give
from training.models import Comment, Thumb


def opens(client, person):
    return client.get(f"/api/people/{person.pk}/").status_code


def block(client, person):
    return client.put(f"/api/people/{person.pk}/block/").status_code


@pytest.fixture
def public(club):
    """archer1 (team A) and b_archer (team B) show their name to everyone, so each may open the other's profile."""
    for who in ("archer1", "b_archer"):
        show(club[who], "everyone")
    return club


# --- removing a friend -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("side", ["from_user", "to_user"])
def test_either_side_ends_a_friendship(side, club, client_for):
    f = befriend(club["archer1"], club["b_archer"])
    s = session(club["archer1"], "friends")
    assert client_for(club["b_archer"]).get(f"/api/sessions/{s.pk}/").status_code == 200
    assert client_for(getattr(f, side)).delete(f"/api/friends/requests/{f.pk}/").status_code == 204
    assert not Friendship.objects.exists()
    assert client_for(club["b_archer"]).get(f"/api/sessions/{s.pk}/").status_code == 404


def test_nobody_else_ends_it(club, client_for):
    f = befriend(club["archer1"], club["b_archer"])
    assert client_for(club["archer2"]).delete(f"/api/friends/requests/{f.pk}/").status_code == 404
    assert Friendship.objects.exists()


# --- blocking --------------------------------------------------------------------------------------------------------


def test_a_block_hides_both_sides_from_each_other(public, client_for):
    me, other = public["archer1"], public["b_archer"]
    mine, theirs = session(me, "everyone"), session(other, "everyone")
    assert block(client_for(me), other) == 204
    for viewer, person, s in ((me, other, theirs), (other, me, mine)):
        c = client_for(viewer)
        assert opens(c, person) == 404
        assert c.get(f"/api/people/{person.pk}/sessions/").status_code == 404
        assert c.get(f"/api/sessions/{s.pk}/").status_code == 404
        assert person.pk not in found(c, person.profile.name)
        assert c.post("/api/friends/requests/", {"user": person.pk}, format="json").status_code == 404


def test_a_block_ends_a_friendship_and_a_request(public, client_for):
    me, other = public["archer1"], public["b_archer"]
    befriend(me, other)
    assert block(client_for(me), other) == 204
    assert not Friendship.objects.exists()
    Friendship.objects.create(from_user=other, to_user=public["b_admin"])  # unrelated rows stay
    assert block(client_for(me), other) == 204  # repeatable
    assert Friendship.objects.count() == 1


def test_a_shared_team_wins(club, client_for):
    me, mate = club["archer1"], club["archer2"]
    s = session(mate, "team")
    assert block(client_for(me), mate) == 204
    c = client_for(me)
    assert c.get(f"/api/people/{mate.pk}/").data["blocked"] is True
    assert c.get(f"/api/sessions/{s.pk}/").status_code == 200
    assert str(s.pk) in {str(r["id"]) for r in c.get("/api/feed/").data["results"]}
    assert c.put(f"/api/sessions/{s.pk}/thumb/").status_code == 200
    # ...but no friend requests either way
    assert c.post("/api/friends/requests/", {"user": mate.pk}, format="json").status_code == 404
    assert client_for(mate).post("/api/friends/requests/", {"user": me.pk}, format="json").status_code == 404


def test_only_someone_you_may_open(club, client_for):
    c = client_for(club["archer1"])
    assert block(c, club["b_archer"]) == 404  # the name is hidden from strangers
    assert block(c, club["archer1"]) == 404
    assert not Block.objects.exists()


def test_lift_and_list(public, client_for):
    me, other = public["archer1"], public["b_archer"]
    c = client_for(me)
    block(c, other)
    assert c.get("/api/blocks/").data == [{"id": other.pk, "name": other.profile.name}]
    assert client_for(other).get("/api/blocks/").data == []
    assert c.delete(f"/api/people/{other.pk}/block/").status_code == 204
    assert opens(c, other) == 200 and c.get("/api/blocks/").data == []


def test_lifting_your_block_keeps_theirs(public, client_for):
    me, other = public["archer1"], public["b_archer"]
    block(client_for(me), other)
    Block.objects.create(blocker=other, blocked=me)
    client_for(me).delete(f"/api/people/{other.pk}/block/")
    assert opens(client_for(me), other) == 404


def test_equipment_and_photos_hide_behind_a_block(public, client_for):
    me, other = public["archer1"], public["b_archer"]
    gear_level(me, "everyone")
    client_for(me).post("/api/bows/", BOW, format="json")
    photo = give(me, "photo", session=session(me, "everyone"))
    c = client_for(other)
    assert len(c.get("/api/bows/", {"owner": me.pk}).data) == 1
    assert [m["id"] for m in c.get("/api/media/", {"owner": me.pk}).data] == [str(photo.pk)]
    block(client_for(me), other)
    assert c.get("/api/bows/", {"owner": me.pk}).data == []
    assert c.get("/api/media/", {"owner": me.pk}).data == []


def test_thumbs_and_comments_of_a_blocked_person_are_hidden_elsewhere(public, client_for):
    """b_admin shares a session with the team (b_archer) and friends (archer1); archer1 blocked b_archer."""
    me, other, host = public["archer1"], public["b_archer"], public["b_admin"]
    befriend(me, host)
    s = session(host, "friends")
    Comment.objects.create(session=s, author=other, text="hidden")
    Comment.objects.create(session=s, author=me, text="mine")
    Thumb.objects.create(session=s, user=other)
    block(client_for(me), other)
    c = client_for(me)
    assert [x["text"] for x in c.get(f"/api/sessions/{s.pk}/comments/").data] == ["mine"]
    assert c.get(f"/api/sessions/{s.pk}/thumbs/").data["thumbs"] == 0
    card = next(r["social"] for r in c.get("/api/feed/").data["results"] if str(r["id"]) == str(s.pk))
    assert (card["thumbs"], card["comments"], card["latest"]["text"]) == (0, 1, "mine")
    o = client_for(other)
    assert [x["text"] for x in o.get(f"/api/sessions/{s.pk}/comments/").data] == ["hidden"]
    assert len(client_for(host).get(f"/api/sessions/{s.pk}/comments/").data) == 2


def test_the_person_answer_says_who_may_be_blocked(club, client_for, make_user):
    me = club["archer1"]
    assert client_for(me).get(f"/api/people/{club['archer2'].pk}/").data["can_block"] is True
    assert client_for(me).get(f"/api/people/{me.pk}/").data["can_block"] is False


# --- data ------------------------------------------------------------------------------------------------------------


def test_the_export_has_only_the_blocks_you_made(public, client_for):
    me, other = public["archer1"], public["b_archer"]
    Block.objects.create(blocker=me, blocked=other)
    Block.objects.create(blocker=public["b_admin"], blocked=me)
    rows = client_for(me).post("/api/me/export/", {"password": "correct-horse-battery"}, format="json").data["blocked"]
    assert [r["person"] for r in rows] == [other.profile.name]


def test_deleting_an_account_deletes_its_blocks(club):
    Block.objects.create(blocker=club["archer1"], blocked=club["b_archer"])
    Block.objects.create(blocker=club["b_admin"], blocked=club["archer1"])
    club["archer1"].delete()
    assert not Block.objects.exists()


def test_transfer_moves_blocks_once(club, make_user):
    old, new, a, b = make_user("old@x.test"), make_user("new@x.test"), club["b_archer"], club["b_admin"]
    Block.objects.create(blocker=old, blocked=a)
    Block.objects.create(blocker=new, blocked=a)
    Block.objects.create(blocker=b, blocked=old)
    Block.objects.create(blocker=old, blocked=new)
    transfer_account(old, new)
    assert sorted(Block.objects.values_list("blocker", "blocked")) == sorted([(new.pk, a.pk), (b.pk, new.pk)])
