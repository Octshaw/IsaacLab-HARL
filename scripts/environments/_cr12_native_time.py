"""Frozen Isaac 4.5 callback-time representation for the new motion route.

Control integration and route scheduling retain their nominal dt.  This module
does not fit observations, install callbacks, or change the physics clock.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import struct

NOMINAL_DT = 1.0 / 120.0
NATIVE_DT = struct.unpack('<f', struct.pack('<f', NOMINAL_DT))[0]
TIME_RESIDUAL_S = 1e-12
MAX_BUSINESS_TICKS = 840


class NativeClockError(ValueError):
    category = 'envelope_freshness'


def clock_manifest():
    return dict(schema='cr12_isaac45_native_callback_clock_v1',
        requested_physics_dt_s=NOMINAL_DT, nominal_control_dt_s=NOMINAL_DT,
        native_callback_dt_s=NATIVE_DT, native_representation='IEEE754 binary32 promoted to Python binary64',
        source='Isaac 4.5 SimulationContext._physics_timer_callback_fn adds callback step_size; accepted prior native clock evidence',
        source_evidence='20261012_cr12_transport_envelope_runtime/attempt_01/transport_envelope_ticks.jsonl',
        configured_dt_is_not_assumed_callback_dt=True,
        recurrence='initial_native_time + business_integer_tick * frozen_native_callback_dt',
        initial_warm_ticks=2, maximum_business_ticks=MAX_BUSINESS_TICKS,
        maximum_total_ticks=842, residual_tolerance_s=TIME_RESIDUAL_S,
        residual_basis='binary64 arithmetic allowance only; binary32 dt is exactly dyadic over this finite 842-tick range',
        fitted_from_current_run=False, route_progress='integer_navigation_tick / 720',
        fd_denominator='frozen_native_callback_dt', parking_span='new_integer_ticks * frozen_native_callback_dt')


def _clock(value):
    if (not isinstance(value, (tuple, list)) or len(value) != 2 or
            type(value[0]) is not int or value[0] < 0 or type(value[1]) not in (int, float) or
            not math.isfinite(value[1])):
        raise NativeClockError('Native clock needs an integer index and a finite source time')
    return value[0], float(value[1])


@dataclass(frozen=True)
class NativeClockContract:
    initial_clock: tuple
    max_business_ticks: int = MAX_BUSINESS_TICKS

    def __post_init__(self):
        initial = _clock(self.initial_clock)
        if (type(self.max_business_ticks) is not int or not 1 <= self.max_business_ticks <= MAX_BUSINESS_TICKS
                or initial[0] != 2 or abs(initial[1]-2*NATIVE_DT) > TIME_RESIDUAL_S):
            raise NativeClockError('Expected original warm2 and the frozen native callback-time origin')
        object.__setattr__(self, 'initial_clock', initial)

    @property
    def native_dt(self):
        return NATIVE_DT

    def evidence(self, actual_clock, business_tick):
        actual = _clock(actual_clock)
        if type(business_tick) is not int or not 0 <= business_tick <= self.max_business_ticks:
            raise NativeClockError('Business integer tick is outside the frozen diagnostic range')
        expected_step = self.initial_clock[0]+business_tick
        expected_time = self.initial_clock[1]+business_tick*NATIVE_DT
        residual = actual[1]-expected_time
        if actual[0] != expected_step or abs(residual) > TIME_RESIDUAL_S:
            raise NativeClockError('Native clock differs from the fixed integer-step/time recurrence')
        return dict(business_tick=business_tick, initial_native_clock=list(self.initial_clock),
            actual_native_clock=list(actual), expected_native_clock=[expected_step, expected_time],
            native_dt_s=NATIVE_DT, nominal_control_dt_s=NOMINAL_DT,
            residual_s=residual, residual_tolerance_s=TIME_RESIDUAL_S,
            nominal_business_time_s=business_tick*NOMINAL_DT,
            native_business_time_s=business_tick*NATIVE_DT)

    def summary(self):
        return dict(**clock_manifest(), initial_native_clock=list(self.initial_clock),
                    admitted_max_business_ticks=self.max_business_ticks)
