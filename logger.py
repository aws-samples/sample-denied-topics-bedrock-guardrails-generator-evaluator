"""
Centralized logging configuration for the RAAI Hackathon Auto Guardrails Evaluation tool.

This module provides a shared logger instance that can be imported and used by all other modules
in the package to ensure consistent logging behavior throughout the application.
"""

import logging

# Configure the root logger
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Create a shared logger for the package
logger = logging.getLogger('auto_guardrails_eval')

# Export the logger as a module-level variable
__all__ = ['logger']
