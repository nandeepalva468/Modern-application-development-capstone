"""
Test to demonstrate that sensitive field values are properly redacted in structured logs.

This test verifies that the redaction processor masks values for sensitive field names
(password, token, api_key, authorization, secret) while preserving safe fields like device_id.

IMPORTANT SAFETY NOTE:
Redaction is a last-resort safety net. Developers must still:
- Never log whole request/response bodies
- Never log personal data (names, emails, phone numbers, etc.)
- Never log nested sensitive structures (auth objects, credential objects, etc.)
- Design logging to exclude sensitive data from the start, then rely on redaction as backup
"""

import asyncio
import json
from io import StringIO
import logging
import sys

import pytest


def test_sensitive_field_redaction_in_structured_logs(capsys):
	"""
	Verify that sensitive field values are redacted while safe fields are preserved.
	"""
	# Import and configure app
	from app.logging_config import configure_logging
	from app.main import app
	
	# Configure logging
	configure_logging()
	
	# Get structlog logger
	import structlog
	logger = structlog.get_logger(__name__)
	
	# Log event with sensitive and safe fields
	logger.info(
		"test_event",
		device_id="RTR-TEST",  # Safe field - should be preserved
		token="DEMO-DO-NOT-USE",  # Sensitive field - should be redacted
		status="online",  # Safe field - should be preserved
		api_key="secret-key-12345",  # Sensitive field - should be redacted
		location="datacenter-1",  # Safe field - should be preserved
	)
	
	# Get captured stderr (where structlog logs to)
	captured = capsys.readouterr()
	output = captured.err
	
	# Parse JSON log
	log_lines = [line for line in output.split('\n') if line.strip() and line.startswith('{')]
	assert len(log_lines) > 0, f"No JSON logs captured. Output: {output}"
	
	log_obj = json.loads(log_lines[-1])  # Get last log entry
	
	# Verify sensitive fields are redacted
	assert log_obj.get("token") == "***", f"Token should be redacted, got: {log_obj.get('token')}"
	assert log_obj.get("api_key") == "***", f"API key should be redacted, got: {log_obj.get('api_key')}"
	
	# Verify safe fields are preserved
	assert log_obj.get("device_id") == "RTR-TEST", f"device_id should be preserved, got: {log_obj.get('device_id')}"
	assert log_obj.get("status") == "online", f"status should be preserved, got: {log_obj.get('status')}"
	assert log_obj.get("location") == "datacenter-1", f"location should be preserved, got: {log_obj.get('location')}"
	
	# Verify event name is present
	assert log_obj.get("event") == "test_event", f"Event name should be present, got: {log_obj.get('event')}"


def test_redaction_case_insensitive(capsys):
	"""
	Verify that redaction works with field names in different cases.
	"""
	from app.logging_config import configure_logging
	configure_logging()
	
	import structlog
	logger = structlog.get_logger(__name__)
	
	# Log with mixed-case sensitive field names
	logger.info(
		"test_mixed_case",
		Password="should-be-redacted",  # Capital P
		TOKEN="also-redacted",  # All caps
		Authorization="Bearer token123",  # Mixed case
		device_id="DEV-123",  # Safe - should be preserved
	)
	
	captured = capsys.readouterr()
	output = captured.err
	log_lines = [line for line in output.split('\n') if line.strip() and line.startswith('{')]
	assert len(log_lines) > 0
	
	log_obj = json.loads(log_lines[-1])
	
	# All sensitive fields with any case should be redacted
	assert log_obj.get("Password") == "***", "Password (capital P) should be redacted"
	assert log_obj.get("TOKEN") == "***", "TOKEN (all caps) should be redacted"
	assert log_obj.get("Authorization") == "***", "Authorization should be redacted"
	
	# Safe fields should be preserved
	assert log_obj.get("device_id") == "DEV-123", "device_id should be preserved"


def test_all_sensitive_field_names_redacted(capsys):
	"""
	Verify that all defined sensitive field names are redacted.
	"""
	from app.logging_config import configure_logging
	configure_logging()
	
	import structlog
	logger = structlog.get_logger(__name__)
	
	# Log with all sensitive field names
	logger.info(
		"test_all_sensitive",
		password="pwd123",
		hashed_password="argon2id-hash",
		token="tok456",
		access_token="access-token-value",
		refresh_token="refresh-token-value",
		api_key="key789",
		authorization="Bearer xyz",
		secret="secret-value",
		jwt_secret_key="signing-key",
		device_id="TEST-DEV",  # Safe field
	)
	
	captured = capsys.readouterr()
	output = captured.err
	log_lines = [line for line in output.split('\n') if line.strip() and line.startswith('{')]
	assert len(log_lines) > 0
	
	log_obj = json.loads(log_lines[-1])
	
	# All sensitive fields should be redacted
	assert log_obj.get("password") == "***"
	assert log_obj.get("hashed_password") == "***"
	assert log_obj.get("token") == "***"
	assert log_obj.get("access_token") == "***"
	assert log_obj.get("refresh_token") == "***"
	assert log_obj.get("api_key") == "***"
	assert log_obj.get("authorization") == "***"
	assert log_obj.get("secret") == "***"
	assert log_obj.get("jwt_secret_key") == "***"
	
	# Safe field should be preserved
	assert log_obj.get("device_id") == "TEST-DEV"


def test_redaction_does_not_affect_non_sensitive_fields(capsys):
	"""
	Verify that redaction only affects exact matches for sensitive field names,
	not substrings or similar fields.
	"""
	from app.logging_config import configure_logging
	configure_logging()
	
	import structlog
	logger = structlog.get_logger(__name__)
	
	# Log with similar but non-sensitive field names
	logger.info(
		"test_similar_fields",
		token="secret-token",  # Sensitive - will be redacted
		token_id="TOKEN-123",  # Safe (not exact match) - should be preserved
		api_key="key-value",  # Sensitive - will be redacted
		api_version="v2",  # Safe (not exact match) - should be preserved
		password_hash="hash123",  # Safe (not exact match) - should be preserved
		has_secret=True,  # Safe (not exact match) - should be preserved
	)
	
	captured = capsys.readouterr()
	output = captured.err
	log_lines = [line for line in output.split('\n') if line.strip() and line.startswith('{')]
	assert len(log_lines) > 0
	
	log_obj = json.loads(log_lines[-1])
	
	# Exact sensitive matches should be redacted
	assert log_obj.get("token") == "***", "Exact 'token' field should be redacted"
	assert log_obj.get("api_key") == "***", "Exact 'api_key' field should be redacted"
	
	# Similar but different field names should be preserved
	assert log_obj.get("token_id") == "TOKEN-123", "token_id (not exact match) should be preserved"
	assert log_obj.get("api_version") == "v2", "api_version (not exact match) should be preserved"
	assert log_obj.get("password_hash") == "hash123", "password_hash (not exact match) should be preserved"
	assert log_obj.get("has_secret") is True, "has_secret (not exact match) should be preserved"
