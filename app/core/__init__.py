"""
MCP Nexus — Core Package.

The 'core' package contains foundational infrastructure that ALL other
modules depend on. Nothing in 'core' should depend on anything outside 'core'.

This is the Dependency Inversion Principle in action:
- High-level modules (services, API) depend on core abstractions
- Core abstractions depend on nothing

Components:
- config.py      : Application configuration (Pydantic Settings)
- exceptions.py  : Custom exception hierarchy
- event_bus.py   : In-memory pub/sub event system
"""
