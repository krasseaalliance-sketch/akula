from app.models import Base


def test_core_client_model_is_registered_before_test_schema_creation():
    assert "core_clients" in Base.metadata.tables
