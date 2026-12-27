"""
Unit tests for password hashing configuration.

Tests that Argon2 is used as the password hasher in test settings
and that check_password works correctly.
"""

from django.contrib.auth.hashers import check_password, make_password


class TestPasswordHashing:
    """Tests for password hashing with Argon2."""

    def test_make_password_uses_argon2(self):
        """
        Test that make_password produces an Argon2 hash.

        In test settings, FastArgon2PasswordHasher is used which
        produces hashes starting with 'argon2$'.
        """
        password = "test_password_123"
        hashed = make_password(password)

        # Argon2 hashes start with 'argon2$'
        assert hashed.startswith("argon2$"), f"Expected Argon2 hash, got: {hashed}"

    def test_check_password_works_with_argon2(self):
        """Test that check_password works with Argon2 hashes."""
        password = "test_password_123"
        hashed = make_password(password)

        # Verify the password can be checked
        assert check_password(password, hashed) is True

    def test_check_password_rejects_wrong_password(self):
        """Test that check_password rejects incorrect passwords."""
        password = "test_password_123"
        wrong_password = "wrong_password"
        hashed = make_password(password)

        assert check_password(wrong_password, hashed) is False

    def test_argon2_hash_structure(self):
        """Test that Argon2 hash has expected structure."""
        password = "test_password_123"
        hashed = make_password(password)

        # Argon2 hash format: argon2$variant$v=19$m=...,t=...,p=...$salt$hash
        parts = hashed.split("$")
        assert parts[0] == "argon2"
        assert len(parts) >= 5  # argon2, variant, params, salt, hash
