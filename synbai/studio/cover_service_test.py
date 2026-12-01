"""Tests for cover request validation."""
import unittest
from .cover_service import CoverRequest, validate_request

class CoverRequestTests(unittest.TestCase):
    def test_valid_request(self) -> None:
        validate_request(CoverRequest("cinematic album cover"))

    def test_empty_prompt_rejected(self) -> None:
        with self.assertRaises(ValueError):
            validate_request(CoverRequest(""))
