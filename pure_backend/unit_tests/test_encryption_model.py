from src.models.user import User
from src.utils.encryption import EncryptedString


def test_user_phone_number_uses_encrypted_type():
    column_type = User.__table__.columns["phone_number"].type
    assert isinstance(column_type, EncryptedString)


def test_user_id_number_uses_encrypted_type():
    column_type = User.__table__.columns["id_number"].type
    assert isinstance(column_type, EncryptedString)
