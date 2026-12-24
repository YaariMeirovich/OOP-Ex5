"""Entry point of the server: uvicorn main:app"""
from backend.app import app

__all__ = ["app"]
