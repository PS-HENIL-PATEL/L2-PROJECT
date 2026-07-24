# =============================================================================
# MCP NEXUS — Main Application Package
# =============================================================================
# WHY __init__.py?
# ----------------
# This file marks the `app/` directory as a Python package.
# Without it, Python cannot import modules from this directory.
#
# INTERVIEW QUESTION:
# "What's the difference between a Python module and a package?"
# Answer: A module is a single .py file. A package is a directory containing
# an __init__.py file, which can contain multiple modules and sub-packages.
# Packages provide namespace organization — just like folders organize files.
#
# WHY is this __init__.py nearly empty?
# Modern Python (3.3+) supports "namespace packages" (implicit packages
# without __init__.py), but explicit __init__.py is still best practice
# because: (1) it's explicit (Zen of Python), (2) it prevents naming
# conflicts, (3) it's where you define the package's public API.
# =============================================================================

"""
MCP Nexus — Main Application Package.

This package contains all backend logic for the MCP Nexus platform:
- core/        : Configuration, exceptions, event bus (foundational infrastructure)
- mcp_servers/ : Demo MCP servers that expose tools, resources, and prompts
- mcp_client/  : MCP client layer that connects to servers
- api/         : FastAPI REST API layer
- models/      : Pydantic data models (schemas)
- services/    : Business logic services
- logging/     : Structured logging infrastructure
- utils/       : Shared utility functions
"""

__version__ = "1.0.0"
