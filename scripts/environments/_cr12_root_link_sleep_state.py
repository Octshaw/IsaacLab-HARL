"""One optional sleep observation; pure transaction with injected native port.

This module neither imports native packages nor grants a source receipt.  A
reported sleep value is diagnostic metadata, never a velocity-validity bit.
"""
from __future__ import annotations

import copy

import numpy as np

from _cr12_root_body_twist_reread import (
    APIS, SHAPES, checked_array, comparison, plain, sample_digest, validate_context,
)

PROFILE = 'cr12_root_link_sleep_state_diagnostic_v1'
SCHEMA = VERSION = 'cr12_root_link_sleep_state_v1'
EVENT_PREFIX = 'root_link_sleep_state_'
QUERY_API = 'IPhysxSimulation.is_sleeping'
ENCODER_API = 'PhysicsSchemaTools.sdfPathToInt'


class SleepEvidenceError(ValueError):
    category = 'ROOT_LINK_SLEEP_STATE_INCONCLUSIVE'


class SleepContextError(SleepEvidenceError):
    category = 'ROOT_LINK_SLEEP_STATE_CONTEXT_INVALID'


class SleepNativeError(SleepEvidenceError):
    category = 'ROOT_LINK_SLEEP_STATE_NATIVE_ERROR'


def validate_first(first, scope, *, expected_profile=PROFILE):
    """Validate original copied data; optional query binding is checked later."""
    if (scope.get('profile') != expected_profile or not isinstance(scope.get('attempt_id'), str)
            or not scope['attempt_id']):
        raise SleepEvidenceError('Explicit sleep diagnostic profile/attempt required')
    row, baseline = scope.get('relative_row'), scope.get('baseline_completed')
    if (type(row) is not int or not 903 <= row <= 1023 or type(baseline) is not int
            or not 2 <= baseline <= 4):
        raise SleepEvidenceError('Sleep observation requires fresh parking rows903..1023')
    expected = validate_context(scope['context'], scope['context'])
    clock = [expected['clock']['post_count'], expected['clock']['completed_time_s']]
    if clock[0] != baseline + row:
        raise SleepEvidenceError('Diagnostic row differs from the fresh baseline')
    index = scope.get('mapping', {}).get('root_body_index')
    if type(index) is not int or not 0 <= index < 7:
        raise SleepEvidenceError('Original AGV row index is invalid')
    arrays = {}
    for kind, api in APIS.items():
        record = first[kind]
        ref = record.get('raw_ref', {})
        if (record.get('api') != api or ref.get('event') != 'mounted_native_getter'
                or type(ref.get('journal_sequence')) is not int or ref['journal_sequence'] < 1
                or record.get('before_clock') != clock or record.get('after_clock') != clock):
            raise SleepEvidenceError('Original getter reference/clock is invalid: ' + api)
        arrays[kind] = checked_array(record['value'], kind).copy()
    return arrays


def query_binding(scope):
    """Interpret only already-established identity; do not query validity."""
    context, mapping = scope['context'], scope.get('mapping', {})
    identity, owner = context['identity'], context['owner']
    stage_id, body_path = identity.get('stage_id'), mapping.get('root_path')
    binding = dict(stage_id=stage_id, body_path=body_path, encoded_body_path=None,
        stage_id_source='runtime.identity.stage_id', body_path_source="info['body_paths']['agv']",
        encoder=ENCODER_API, api=QUERY_API, valid=False, reason=None)
    if type(stage_id) is not int or stage_id <= 0:
        binding['reason'] = 'Current actual Stage ID is unavailable'
        return binding
    observed = owner.get('observed_identity', owner.get('identity', {}))
    if observed.get('stage_id') != stage_id:
        binding['reason'] = 'Current Stage ID differs from admitted owner identity'
        return binding
    paths, index = mapping.get('body_paths'), mapping.get('root_body_index')
    prim_paths = mapping.get('articulation_paths')
    if (not isinstance(body_path, str) or not body_path.startswith('/')
            or not isinstance(paths, list) or len(paths) != 7 or paths[index] != body_path
            or prim_paths != [body_path]):
        binding['reason'] = 'Fresh AGV path differs from admitted native body/root mapping'
        return binding
    binding['valid'] = True
    return binding


def raw_return_snapshot(value):
    """Preserve original type: int/np.bool_/None must never become bool."""
    # plain builds independent JSON-safe containers, without invoking arbitrary
    # object __deepcopy__ methods on unsupported optional returns.
    return dict(type=type(value).__module__ + '.' + type(value).__name__, value=plain(value))


def _error(exc, category=None):
    return dict(type=type(exc).__name__, message=str(exc),
        category=category or getattr(exc, 'category', 'ROOT_LINK_SLEEP_STATE_QUERY_ERROR'))


class RootLinkSleepState:
    """At most one query; optional UNKNOWN never substitutes for a hard guard."""
    def __init__(self, *, profile=PROFILE, schema=SCHEMA, event_prefix=EVENT_PREFIX,
                 observe_equal=False):
        self.profile, self.schema, self.event_prefix = profile, schema, event_prefix
        self.observe_equal = observe_equal
        self.used = False
        self.last_result = None

    def observe(self, first, scope, *, sample, context_now, query_sleep,
                encode_body_path, durable_save, severe_error=None):
        quiet = dict(schema=self.schema, triggered=False, transaction_status='NOT_RUN',
            sleep_query='NOT_RUN', sleep_state='UNKNOWN', original_guard_allowed=True,
            context_valid=True, original_sample_unchanged=True,
            counts=dict(attempted=0, returned=0, exception=0), refs=[], error=None)
        if self.used:
            return dict(quiet, reason='ALREADY_USED')
        arrays = validate_first(first, scope, expected_profile=self.profile)
        expected = copy.deepcopy(scope['context'])
        first_comparison = comparison(arrays['root'][0], arrays['link'][0, scope['mapping']['root_body_index']])
        if first_comparison['exact_equal'] and not self.observe_equal:
            return dict(quiet, reason='FIRST_VALUES_EQUAL')
        self.used = True  # Before any persistence, encoding, or extra query.
        before_sample = plain(sample)
        before_sha = sample_digest(sample)
        result = dict(quiet, triggered=True, transaction_status='INCONCLUSIVE',
            reason='SCHEDULED_OBSERVATION' if self.observe_equal else 'FIRST_EXACT_DIFFERENCE', original_guard_allowed=False,
            context_valid=False, first_comparison=first_comparison,
            query_available=callable(query_sleep), binding_valid=False, binding=None,
            raw_return=None, source_receipt_issued=False, severe_native_error=None)
        result['refs'], result['counts'] = [], dict(attempted=0, returned=0, exception=0)

        def save(suffix, **fields):
            row = dict(event=self.event_prefix+suffix, schema=self.schema, scope=plain(scope), **fields)
            ref = durable_save(row)
            if (not isinstance(ref, dict) or ref.get('event') != row['event']
                    or type(ref.get('journal_sequence')) is not int or ref['journal_sequence'] < 1):
                raise SleepEvidenceError('Sleep evidence did not receive a durable reference')
            result['refs'].append(copy.deepcopy(ref))

        def current_context():
            try:
                actual = copy.deepcopy(context_now())
                validate_context(actual, expected)
                return actual
            except Exception as exc:
                raise SleepContextError(str(exc)) from exc

        def check_severe():
            if severe_error is not None:
                try:
                    value = severe_error()  # Existing error monitor, never a native getter.
                    if value is not None and value is not False:
                        raise SleepNativeError('Existing native error monitor reported: ' + str(value))
                except Exception as exc:
                    result['severe_native_error'] = _error(exc)
                    raise SleepNativeError('Existing native error monitor rejected further operations') from exc

        try:
            save('begin', first=plain(first), R0=plain(arrays['root']), L0=plain(arrays['link']),
                first_comparison=first_comparison, sample_before=before_sample,
                sample_sha256=before_sha, source_state='PENDING_ORIGINAL_GUARDS')
            current_context()
            result['context_valid'] = True
            check_severe()
            binding = query_binding(scope)
            result['binding'] = binding
            if binding['valid'] and callable(encode_body_path):
                try:
                    encoded = encode_body_path(binding['body_path'])
                    binding['encoded_return'] = raw_return_snapshot(encoded)
                    if type(encoded) is not int or not 0 <= encoded < 2**64:
                        raise ValueError('Body path encoder did not return a uint64 integer')
                    binding['encoded_body_path'] = encoded
                except Exception as exc:
                    binding.update(valid=False, reason='Body path encoding is unavailable', error=_error(exc))
            elif binding['valid']:
                binding.update(valid=False, reason='Body path encoder is not available')
            result['binding_valid'] = binding['valid']
            save('binding', binding=plain(binding), query_available=result['query_available'])
            before_context = current_context()
            check_severe()
            if not binding['valid'] or not result['query_available']:
                result.update(sleep_query='NOT_AVAILABLE',
                    error=dict(type='Unavailable', category='ROOT_LINK_SLEEP_STATE_OPTIONAL_UNKNOWN',
                        message=binding.get('reason') or 'Sleep query interface is not available'))
                save('unavailable', binding=plain(binding), error=result['error'], counts=result['counts'])
            else:
                save('attempt', api=QUERY_API, binding=plain(binding), before_context=plain(before_context))
                result['counts']['attempted'] += 1
                try:
                    value = query_sleep(binding['stage_id'], binding['encoded_body_path'])
                except Exception as exc:
                    result['counts']['exception'] += 1
                    result.update(sleep_query='EXCEPTION', error=_error(exc))
                    save('exception', error=result['error'], counts=copy.deepcopy(result['counts']))
                    if isinstance(exc, (SleepContextError, SleepNativeError)):
                        raise
                else:
                    result['counts']['returned'] += 1
                    result.update(sleep_query='RETURNED', raw_return=raw_return_snapshot(value))
                    # Preserve the actual return BEFORE context/type qualification.
                    save('returned', raw_return=copy.deepcopy(result['raw_return']),
                        counts=copy.deepcopy(result['counts']))
            try:
                after_context = copy.deepcopy(context_now())
            except Exception as exc:
                raise SleepContextError(str(exc)) from exc
            save('context', after_context=plain(after_context))
            try:
                validate_context(after_context, expected)
            except Exception as exc:
                raise SleepContextError(str(exc)) from exc
            result['context_valid'] = True
            check_severe()
            result['original_sample_unchanged'] = sample_digest(sample) == before_sha
            if not result['original_sample_unchanged']:
                raise SleepEvidenceError('Original source sample changed during sleep observation')
            if result['sleep_query'] == 'RETURNED' and result['raw_return']['type'] == 'builtins.bool':
                result.update(sleep_state='API_REPORTED_TRUE' if result['raw_return']['value'] else 'API_REPORTED_FALSE',
                    transaction_status='COMPLETE')
            elif result['sleep_query'] == 'RETURNED':
                result['error'] = dict(type='NonBooleanReturn', category='ROOT_LINK_SLEEP_STATE_OPTIONAL_UNKNOWN',
                    message='Returned value is not an actual bool')
            result['original_guard_allowed'] = True
            save('end', binding=plain(binding), sleep_query=result['sleep_query'], sleep_state=result['sleep_state'],
                transaction_status=result['transaction_status'], raw_return=result['raw_return'],
                context_valid=True, original_sample_unchanged=True, original_guard_allowed=True,
                sample_after_sha256=sample_digest(sample), counts=copy.deepcopy(result['counts']), error=result['error'])
        except Exception as exc:
            result.update(transaction_status='INCONCLUSIVE', original_guard_allowed=False,
                sleep_state='UNKNOWN', error=_error(exc))
            result['original_sample_unchanged'] = sample_digest(sample) == before_sha
            if isinstance(exc, SleepContextError):
                result['context_valid'] = False
            try:
                save('error', error=result['error'], sleep_query=result['sleep_query'], sleep_state='UNKNOWN',
                    context_valid=result['context_valid'], original_guard_allowed=False,
                    original_sample_unchanged=result['original_sample_unchanged'],
                    sample_after_sha256=sample_digest(sample), counts=copy.deepcopy(result['counts']))
            except Exception as persistence_exc:
                result['persistence_error'] = _error(persistence_exc)
        self.last_result = copy.deepcopy(result)
        return result

    def summary(self):
        if self.last_result is None:
            return dict(schema=self.schema, used=self.used, triggered=False, transaction_status='NOT_RUN',
                sleep_query='NOT_RUN', sleep_state='UNKNOWN', counts=dict(attempted=0, returned=0, exception=0))
        return dict(copy.deepcopy(self.last_result), used=self.used)
