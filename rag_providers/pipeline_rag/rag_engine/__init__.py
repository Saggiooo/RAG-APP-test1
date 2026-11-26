"""Shared, versioned RAG engine used by every experimental pipeline."""

from .registry import PIPELINES, get_pipeline

__all__ = ["PIPELINES", "get_pipeline"]
