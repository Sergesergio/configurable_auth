import pytest

from apps.accounts.public import AccountNotFound, create_account
from apps.applications.public import register_application
from apps.audit.public import AuditEvents, find_events
from apps.authorization.public import (
    InvalidRoleDefinition,
    UnknownRoles,
    delete_role,
    get_account_authorization,
    has_permission,
    list_roles,
    set_account_roles,
    upsert_role,
)

pytestmark = pytest.mark.django_db


def make_app(slug="shop"):
    return register_application(name=slug.title(), slug=slug)


def make_account(application):
    return create_account(application_id=application.id)


def test_a_role_is_created_updated_and_listed():
    app = make_app()

    upsert_role(
        application_id=app.id,
        name="editor",
        permissions=["posts.write", "Posts.Read", "posts.read"],
        description="Writes posts",
    )
    [role] = list_roles(application_id=app.id)
    assert role.name == "editor" and role.description == "Writes posts"
    assert role.permissions == ["posts.read", "posts.write"]

    upsert_role(application_id=app.id, name="editor", permissions=["posts.read"])
    [role] = list_roles(application_id=app.id)
    assert role.permissions == ["posts.read"]


def test_role_names_and_permission_codes_are_validated():
    app = make_app()

    for name in ("", "Admin", "1editor", "has space", "x" * 51):
        with pytest.raises(InvalidRoleDefinition):
            upsert_role(application_id=app.id, name=name, permissions=[])
    for codes in (["has space"], [""], ["a" * 65], "not-a-list", [f"p{i}" for i in range(101)]):
        with pytest.raises(InvalidRoleDefinition):
            upsert_role(application_id=app.id, name="ok", permissions=codes)
    assert list_roles(application_id=app.id) == []


def test_roles_and_accounts_are_scoped_to_their_application():
    shop, blog = make_app("shop"), make_app("blog")
    shop_account, blog_account = make_account(shop), make_account(blog)
    upsert_role(application_id=shop.id, name="editor", permissions=["posts.write"])

    with pytest.raises(UnknownRoles):
        set_account_roles(application_id=blog.id, account_id=blog_account.id, role_names=["editor"])
    with pytest.raises(AccountNotFound):
        set_account_roles(application_id=blog.id, account_id=shop_account.id, role_names=[])

    upsert_role(application_id=blog.id, name="editor", permissions=["blog.write"])
    result = set_account_roles(
        application_id=blog.id, account_id=blog_account.id, role_names=["editor"]
    )
    assert result.permissions == ("blog.write",)


def test_setting_roles_replaces_the_set_and_computes_permissions():
    app = make_app()
    account = make_account(app)
    upsert_role(application_id=app.id, name="editor", permissions=["posts.write", "posts.read"])
    upsert_role(application_id=app.id, name="viewer", permissions=["posts.read", "comments.read"])
    arguments = {"application_id": app.id, "account_id": account.id}

    both = set_account_roles(role_names=["viewer", "editor"], **arguments)
    assert both.roles == ("editor", "viewer")
    assert both.permissions == ("comments.read", "posts.read", "posts.write")

    only_viewer = set_account_roles(role_names=["viewer"], **arguments)
    assert only_viewer.roles == ("viewer",)
    assert only_viewer.permissions == ("comments.read", "posts.read")

    assert set_account_roles(role_names=[], **arguments).roles == ()


def test_unknown_roles_are_rejected_and_nothing_changes():
    app = make_app()
    account = make_account(app)
    upsert_role(application_id=app.id, name="editor", permissions=["posts.write"])
    upsert_role(application_id=app.id, name="viewer", permissions=[])
    arguments = {"application_id": app.id, "account_id": account.id}
    set_account_roles(role_names=["editor"], **arguments)

    with pytest.raises(UnknownRoles) as exc_info:
        set_account_roles(role_names=["viewer", "ghost"], **arguments)

    assert exc_info.value.roles == ["ghost"]
    assert get_account_authorization(account.id).roles == ("editor",)


def test_deleting_a_role_removes_it_from_accounts():
    app = make_app()
    account = make_account(app)
    upsert_role(application_id=app.id, name="editor", permissions=["posts.write"])
    set_account_roles(application_id=app.id, account_id=account.id, role_names=["editor"])

    assert delete_role(application_id=app.id, name="editor") is True

    assert get_account_authorization(account.id).roles == ()
    assert delete_role(application_id=app.id, name="editor") is False


def test_an_account_cannot_hold_too_many_roles():
    app = make_app()
    account = make_account(app)
    names = [f"role-{i}" for i in range(21)]
    for name in names:
        upsert_role(application_id=app.id, name=name, permissions=[])

    with pytest.raises(InvalidRoleDefinition):
        set_account_roles(application_id=app.id, account_id=account.id, role_names=names)


def test_permissions_can_be_checked():
    app = make_app()
    account = make_account(app)
    upsert_role(application_id=app.id, name="editor", permissions=["posts.write"])
    set_account_roles(application_id=app.id, account_id=account.id, role_names=["editor"])

    assert has_permission(account.id, "posts.write") is True
    assert has_permission(account.id, "POSTS.WRITE") is True
    assert has_permission(account.id, "posts.delete") is False


def test_role_changes_are_audited_with_their_actor():
    app = make_app()
    account = make_account(app)
    upsert_role(application_id=app.id, name="editor", permissions=[], actor="api_key:abc")
    upsert_role(application_id=app.id, name="viewer", permissions=[])
    arguments = {"application_id": app.id, "account_id": account.id, "actor": "api_key:abc"}

    set_account_roles(role_names=["editor"], **arguments)
    set_account_roles(role_names=["viewer"], **arguments)

    assigned = find_events(event=AuditEvents.ROLE_ASSIGNED, account_id=account.id)
    revoked = find_events(event=AuditEvents.ROLE_REVOKED, account_id=account.id)
    assert {event.metadata["role"] for event in assigned} == {"editor", "viewer"}
    assert [event.metadata["role"] for event in revoked] == ["editor"]
    assert assigned[0].actor == "api_key:abc"
    assert len(find_events(event=AuditEvents.ROLE_DEFINED, application_id=app.id)) == 2
