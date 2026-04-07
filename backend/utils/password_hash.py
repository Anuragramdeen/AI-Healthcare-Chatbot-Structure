"""Backward-compatible password helper imports."""

from .hash import hash_password, verify_password

__all__ = ["hash_password", "verify_password"]
