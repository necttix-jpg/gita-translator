"""
Vercel serverless function wrapper for Flask app.
This file exposes the Flask application as a serverless function.

Vercel's Python runtime automatically detects the 'app' object
and uses it as the WSGI application handler.
"""
import sys
from pathlib import Path

# Add parent directory to path so we can import app
sys.path.insert(0, str(Path(__file__).parent.parent))

from app import app

# Vercel's Python runtime expects the Flask app object to be available
# It will automatically wrap it as a serverless function
__all__ = ['app']

