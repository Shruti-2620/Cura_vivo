"""Capabilities: vendor-neutral engine + optional per-vendor adapters.

Generic code (spec/call/registry/credentials) does not encode product rules.
Vendor adapters live under ``plugins/capabilities/<vendor>/`` (e.g. google/).
Seeds under ``seeds/`` feed ``integration_providers`` via migrate_capabilities.
"""
