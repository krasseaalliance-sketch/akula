from app.services import ROLE_PERMISSIONS


def test_yacht_manage_is_owner_and_admin_only():
    assert "yacht.manage" in ROLE_PERMISSIONS["OWNER"]
    assert "yacht.manage" in ROLE_PERMISSIONS["ADMIN"]
    assert "yacht.manage" not in ROLE_PERMISSIONS["MANAGER"]
    assert "yacht.manage" not in ROLE_PERMISSIONS["OPERATOR"]
