"""Validated continuously compounded zero curve with explicit flat extrapolation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

from .errors import DataValidationError
from .schemas import CurveNode


@dataclass(frozen=True, slots=True)
class CurveQuote:
    zero_rate: float
    extrapolated: bool


class ZeroCurve:
    def __init__(self, nodes: Iterable[CurveNode]):
        ordered = sorted(nodes, key=lambda node: node.tenor_years)
        if not ordered:
            raise DataValidationError("reference curve must contain at least one node")
        if len({node.tenor_years for node in ordered}) != len(ordered):
            raise DataValidationError("reference curve contains duplicate tenors")
        for node in ordered:
            if not math.isfinite(node.zero_rate):
                raise DataValidationError("curve zero rates must be finite")
        self._nodes = tuple(ordered)

    @property
    def nodes(self) -> tuple[CurveNode, ...]:
        return self._nodes

    def zero_rate(self, tenor_years: float) -> CurveQuote:
        if not math.isfinite(tenor_years) or tenor_years < 0:
            raise DataValidationError("curve lookup tenor must be finite and non-negative")
        if len(self._nodes) == 1 or tenor_years <= self._nodes[0].tenor_years:
            return CurveQuote(self._nodes[0].zero_rate, tenor_years < self._nodes[0].tenor_years)
        if tenor_years >= self._nodes[-1].tenor_years:
            return CurveQuote(self._nodes[-1].zero_rate, tenor_years > self._nodes[-1].tenor_years)
        for left, right in zip(self._nodes, self._nodes[1:]):
            if left.tenor_years <= tenor_years <= right.tenor_years:
                weight = (tenor_years - left.tenor_years) / (right.tenor_years - left.tenor_years)
                return CurveQuote(left.zero_rate + weight * (right.zero_rate - left.zero_rate), False)
        raise AssertionError("validated curve interpolation failed")

