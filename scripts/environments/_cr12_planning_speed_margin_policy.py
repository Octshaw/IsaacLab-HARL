"""Fixed, versioned planning margin; independent of the actual native guard.

The bound applies only to adjacent active target-consumption endpoints when the
existing independent pose/consumption/FD predicates hold. It is not a dynamics
guarantee and does not change observation, arm, idle or native speed checks.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json
import math

from _cr12_demo_spec import PROFILE as DEMO_PROFILE
PROFILE = 'cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2'
PROFILES = (PROFILE,DEMO_PROFILE)
POLICY_ID = 'active_consumption_linear_margin_v1'
H_NATIVE = 0.008333333767950535
L_MAX = 0.00051
E_OBS = 0.00006100051
E_Q = 4.131962794519593e-7
NATIVE_FD_LINEAR_BOUND = 0.0017
PLANNING_V_MAX = (0.1 + 5e-6) - NATIVE_FD_LINEAR_BOUND - 2*(E_OBS + E_Q)/H_NATIVE
FIRST_ROUTE_CAP = 3630
CONTINUATION_ROUTE_CAP = 3413


def _payload():
    return dict(schema='cr12_planning_speed_margin_policy_v1', policy_id=POLICY_ID,
        profile=PROFILE, derivation_version=POLICY_ID,
        h_native=H_NATIVE, L_max=L_MAX, E_obs=E_OBS, e_q=E_Q,
        native_FD_linear_bound=NATIVE_FD_LINEAR_BOUND, planning_v_max=PLANNING_V_MAX,
        first_route_cap=FIRST_ROUTE_CAP, continuation_route_cap=CONTINUATION_ROUTE_CAP,
        units=dict(h_native='s',L_max='m',E_obs='m',e_q='m',
            native_FD_linear_bound='m/s',planning_v_max='m/s'),
        formula='(0.1 + 5e-6) - 0.0017 - 2*(E_obs + e_q)/h_native',
        N_rule='max(900,ceil(max(900*h_native,1.875*d/planning_v_max,1.875*abs(shortest_dyaw)/0.15)/h_native))',
        target_count='N+3', coordinate_domain_m=4.,
        angular_time_law_limit_rps=.15,
        quantized_agv_interval_upper_mps=PLANNING_V_MAX+2*E_Q/H_NATIVE,
        actual_native_speed_comparison='original (0.1 + 5e-6), unchanged',
        application_domain='adjacent active target-consumption endpoints, including final repeated packets',
        excluded_phases=['no-submission observation','arm','capture','OFF','idle'],
        premises=['root/AGV position <= 10um','AGV/carrier@M0 position <= 50um',
            'carrier/packet position <= 1um and rotation <= 1urad',
            'same-point native-root versus actual-root FD <= 0.0017m/s'],
        runtime_guarantee=False)


def _hash(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


POLICY_SHA256 = _hash(_payload())


@dataclass(frozen=True)
class PlanningSpeedMarginPolicy:
    """Only the explicitly approved complete parameter tuple is constructible."""
    policy_id: str = POLICY_ID
    profile: str = PROFILE
    h_native: float = H_NATIVE
    L_max: float = L_MAX
    E_obs: float = E_OBS
    e_q: float = E_Q
    native_FD_linear_bound: float = NATIVE_FD_LINEAR_BOUND
    planning_v_max: float = PLANNING_V_MAX
    first_route_cap: int = FIRST_ROUTE_CAP
    continuation_route_cap: int = CONTINUATION_ROUTE_CAP

    def __post_init__(self):
        expected=_payload()
        if any(type(getattr(self,key)) is not type(expected[key]) or getattr(self,key)!=expected[key]
               for key in self.__dataclass_fields__):
            raise ValueError('Planning policy differs from the explicitly approved fixed parameters')

    def manifest(self):
        self.__post_init__()
        return dict(_payload(),policy_sha256=POLICY_SHA256)

    def identity(self):
        self.__post_init__()
        return dict(policy_id=POLICY_ID,policy_sha256=POLICY_SHA256,profile=PROFILE)

    def validate_domain(self, *, lever_m, h_native, coordinate_domain_m):
        self.__post_init__()
        if not math.isfinite(float(lever_m)) or not 0 <= float(lever_m) <= L_MAX:
            raise ValueError('Planning policy input domain: frozen M0 translation must be <= 0.00051m')
        if h_native!=H_NATIVE or coordinate_domain_m!=4.:
            raise ValueError('Planning policy input domain: native h or coordinate quantization domain differs')
        return dict(passed=True,frozen_M0_translation_norm_m=float(lever_m),
            frozen_M0_translation_limit_m=L_MAX,h_native=H_NATIVE,coordinate_domain_m=4.,
            qualification='INPUT_DOMAIN_ONLY; independent runtime consumption/pose/FD predicates remain required')


POLICY = PlanningSpeedMarginPolicy()


def require_policy(policy, profile):
    if profile not in PROFILES or type(policy) is not PlanningSpeedMarginPolicy:
        raise ValueError('Explicit speed-margin profile and immutable planning policy required together')
    policy.__post_init__()
    return policy


def policy_from_identity(identity):
    if identity!=POLICY.identity():
        raise ValueError('Planning policy identity/hash/profile differs')
    return POLICY
