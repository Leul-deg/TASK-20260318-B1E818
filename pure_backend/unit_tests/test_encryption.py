import pytest

from src.utils.encryption import EncryptedString, encryption_manager


def test_encrypt_then_decrypt_roundtrip():
    plain = "sensitive-value"
    enc = encryption_manager.encrypt(plain)
    dec = encryption_manager.decrypt(enc)
    assert dec == plain


def test_encrypt_same_value_twice_is_different():
    plain = "same-input"
    enc1 = encryption_manager.encrypt(plain)
    enc2 = encryption_manager.encrypt(plain)
    assert enc1 != enc2


def test_decrypt_invalid_value_raises_value_error():
    with pytest.raises(ValueError):
        encryption_manager.decrypt("not-a-valid-token")


def test_encrypted_string_none_pass_through():
    t = EncryptedString(255)
    assert t.process_bind_param(None, None) is None
    assert t.process_result_value(None, None) is None
