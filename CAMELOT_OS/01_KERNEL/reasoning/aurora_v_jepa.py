"""
AURORA V-JEPA Compatibility Layer
Delegates to the unified AuroraEngine in aurora_vision.py.
Kept for backward compatibility with existing imports.
"""

from reasoning.aurora_vision import AuroraEngine, aurora

# Re-export under old name
AuroraVision = AuroraEngine
