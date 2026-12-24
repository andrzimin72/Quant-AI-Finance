#!/usr/bin/env python3
"""
================================================================================
QuantAI-Finance-Engine — Legacy Setup Shim
================================================================================
This file exists ONLY for backward compatibility with older pip versions
and tools that don't yet support PEP 621 (pyproject.toml).

All actual project metadata, dependencies, and tool configurations are
defined in pyproject.toml — this file is intentionally minimal.

For modern installation, use:
    pip install -e .

For legacy installation (older pip):
    python setup.py install

Author: Andre Zimin
Version: 2.0.0
Apache License, Version 2.0
================================================================================
"""

from setuptools import setup

# =============================================================================
# MINIMAL SETUP CALL
# =============================================================================
# All configuration is read from pyproject.toml automatically.
# We only provide the package name here as a fallback.
# =============================================================================
if __name__ == "__main__":
    setup(
        name="quantai-finance-engine",
        # All other metadata (version, dependencies, etc.) comes from pyproject.toml
    )
