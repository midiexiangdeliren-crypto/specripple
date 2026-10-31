"""Shared data model."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Invoice:
    id: str
    currency: str
    amount: int
