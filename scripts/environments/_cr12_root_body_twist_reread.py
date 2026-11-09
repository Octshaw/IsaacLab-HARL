"""One explicitly enabled, evidence-only COM-twist reread transaction.

Only NumPy/stdlib are used here. Native ownership and callable provenance belong
to the mounted adapter; this module never declares a getter side-effect-free.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math

import numpy as np

PROFILE = 'cr12_root_body_twist_reread_diagnostic_v1'
SCHEMA = 'cr12_root_body_twist_reread_v1'
VERSION = SCHEMA
EVENT_PREFIX = 'root_body_twist_reread_'
APIS = {'root': 'get_root_velocities', 'link': 'get_link_velocities'}
SHAPES = {'root': (1, 6), 'link': (1, 7, 6)}
ORIGINAL_LIMIT = 1e-4


class RereadEvidenceError(ValueError):
    category = 'ROOT_BODY_TWIST_REREAD_INCONCLUSIVE'


def plain(value):
    """Preserve invalid diagnostic values explicitly; never manufacture zero."""
    if isinstance(value, np.ndarray):
        return plain(value.tolist())
    if isinstance(value, np.generic):
        return plain(value.item())
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return {'nonfinite': 'NaN' if math.isnan(value) else '+Infinity' if value > 0 else '-Infinity'}
    if value is None or type(value) in (str, int, float, bool):
        return value
    return {'python_type': type(value).__module__ + '.' + type(value).__name__}


def sample_digest(sample):
    return hashlib.sha256(json.dumps(plain(sample), sort_keys=True,
        separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def diagnostic_snapshot(raw):
    """Copy before descriptors, context callbacks, validation, or another read."""
    if isinstance(raw, np.ndarray):
        copied = raw.copy()
        return copied, dict(descriptor=dict(type=type(raw).__module__ + '.' + type(raw).__name__,
            dtype=str(raw.dtype), shape=list(raw.shape), strides_bytes=list(raw.strides),
            contiguous=bool(raw.flags.c_contiguous), device='cpu', device_ordinal=-1,
            data_address=int(raw.ctypes.data)), values=plain(copied))
    return raw, dict(descriptor=dict(type=type(raw).__module__ + '.' + type(raw).__name__,
        is_array=False), values=plain(raw))


def checked_array(value, kind):
    if (not isinstance(value, np.ndarray) or value.shape != SHAPES[kind]
            or value.dtype != np.float32 or not value.flags.c_contiguous
            or not np.isfinite(value).all()):
        raise RereadEvidenceError('Invalid original float32 CPU array: ' + kind)
    return value


def validate_context(actual, expected):
    """Compare original nested runtime context, without inventing a clock schema."""
    if not isinstance(actual, dict) or plain(actual) != plain(expected):
        raise RereadEvidenceError('Diagnostic owner/Stage/view/PLAY/clock changed')
    for key in ('owner', 'identity', 'view_identity', 'clock'):
        if not isinstance(actual.get(key), dict):
            raise RereadEvidenceError('Missing actual diagnostic context: ' + key)
    clock, owner = actual['clock'], actual['owner']
    if (clock.get('phase') != 'OUTSIDE_STEP' or clock.get('pending') != 0
            or type(clock.get('post_count')) is not int or clock['post_count'] < 1
            or clock.get('pre_count') != clock['post_count']
            or not isinstance(clock.get('completed_time_s'), (int, float))
            or not math.isfinite(clock['completed_time_s'])
            or plain(owner.get('clock')) != plain(clock)):
        raise RereadEvidenceError('Diagnostic requires original OUTSIDE_STEP owner clock')
    if any(type(owner.get(k)) is not int or owner[k] < 1 for k in ('owner_token', 'accepted_sequence')):
        raise RereadEvidenceError('Diagnostic owner token/sequence missing')
    return copy.deepcopy(actual)


def comparison(left, right):
    """Exact numerical equality; signed zero is equal. No new acceptance epsilon."""
    left, right = np.asarray(left, dtype=np.float64), np.asarray(right, dtype=np.float64)
    if left.shape != right.shape or left.shape[-1:] != (6,) or not (
            np.isfinite(left).all() and np.isfinite(right).all()):
        raise RereadEvidenceError('Comparison requires finite equally-shaped six-component data')
    delta = left-right
    return dict(exact_equal=bool(np.array_equal(left, right)), difference=delta.tolist(),
        max_abs=float(np.max(np.abs(delta))),
        linear_max_abs_mps=float(np.max(np.abs(delta[..., :3]))),
        angular_max_abs_rps=float(np.max(np.abs(delta[..., 3:]))))


def compare_values(r0, l0, *, index, r1=None, l1=None):
    result = {'R0_minus_L0_AGV': comparison(r0[0], l0[0, index])}
    if l1 is not None:
        result.update(L1_minus_L0=comparison(l1, l0),
            L1_AGV_minus_R0=comparison(l1[0, index], r0[0]))
    if r1 is not None:
        result['R1_minus_R0'] = comparison(r1, r0)
    if r1 is not None and l1 is not None:
        result['R1_minus_L1_AGV'] = comparison(r1[0], l1[0, index])
    return result


def validate_first(first, scope):
    if scope.get('profile') != PROFILE or not isinstance(scope.get('attempt_id'), str) or not scope['attempt_id']:
        raise RereadEvidenceError('Only the explicit diagnostic profile/attempt is enabled')
    row, baseline = scope.get('relative_row'), scope.get('baseline_completed')
    if type(row) is not int or not 903 <= row <= 1023 or type(baseline) is not int or not 2 <= baseline <= 4:
        raise RereadEvidenceError('Reread is restricted to fresh admitted parking rows903..1023')
    expected = validate_context(scope['context'], scope['context'])
    if expected['clock']['post_count'] != baseline+row:
        raise RereadEvidenceError('Relative row differs from fresh completed baseline')
    mapping = scope['mapping']; index = mapping.get('root_body_index')
    if (type(index) is not int or not 0 <= index < 7 or len(mapping.get('body_paths', [])) != 7
            or mapping['body_paths'][index] != mapping.get('root_path')):
        raise RereadEvidenceError('Original floating AGV name/path/index binding differs')
    arrays = {}
    for kind in ('root', 'link'):
        packet = first[kind]
        if packet.get('api') != APIS[kind] or packet.get('raw_ref', {}).get('event') != 'mounted_native_getter':
            raise RereadEvidenceError('First values require original getter event references')
        if type(packet['raw_ref'].get('journal_sequence')) is not int or packet['raw_ref']['journal_sequence'] < 1:
            raise RereadEvidenceError('First getter durable sequence missing')
        if packet.get('before_clock') != packet.get('after_clock') or list(packet['before_clock']) != [
                expected['clock']['post_count'], expected['clock']['completed_time_s']]:
            raise RereadEvidenceError('First getter clock differs from diagnostic boundary')
        arrays[kind] = checked_array(packet['value'], kind).copy()
    return arrays


def buffer_snapshot(buffers, originals):
    result = {}
    for kind in ('root', 'link'):
        if kind not in buffers:
            result[kind] = dict(status='UNKNOWN', reason='return object not retained')
            continue
        try:
            copied, packet = diagnostic_snapshot(buffers[kind])
            checked_array(copied, kind)
            result[kind] = dict(status='UNCHANGED' if np.array_equal(copied, originals[kind]) else 'CHANGED',
                packet=packet, comparison=comparison(copied, originals[kind]))
        except Exception as exc:
            result[kind] = dict(status='UNKNOWN', error=dict(type=type(exc).__name__, message=str(exc)))
    return result


class RootBodyTwistReread:
    """One transaction. It records facts, never replaces or qualifies a sample."""
    def __init__(self):
        self.used = False
        self.last_result = None

    def observe(self, first, scope, *, sample, original_buffers, context_now,
                read_link, read_root, durable_save):
        arrays = validate_first(first, scope)
        values = compare_values(arrays['root'], arrays['link'], index=scope['mapping']['root_body_index'])
        result = dict(schema=SCHEMA, triggered=False, transaction_status='NOT_RUN',
            reason='ALREADY_USED' if self.used else 'EQUAL_FIRST_VALUES',
            scope=plain(scope), first_comparison=values['R0_minus_L0_AGV'],
            counts={k:dict(attempted=0, returned=0, exception=0) for k in ('link', 'root')},
            repeats={}, refs=[], error=None, context_valid=None,
            original_sample_unchanged=True, canonical_source='NOT_SELECTED',
            original_guard='NOT_RUN_BY_DIAGNOSTIC', source_receipt_issued=False,
            extra_physics=0, extra_update=0, extra_control_writes=0)
        if self.used or result['first_comparison']['exact_equal']:
            return result
        self.used = True
        result.update(triggered=True, reason='FIRST_EXACT_DIFFERENCE', transaction_status='PARTIAL')
        original_sample = plain(sample)
        original_digest = sample_digest(sample)
        copied_repeats = {}
        returned_copies = {}

        def save(suffix, **data):
            ref = durable_save(dict(event=EVENT_PREFIX+suffix, schema=SCHEMA,
                scope=plain(scope), **plain(data)))
            result['refs'].append(copy.deepcopy(ref))
            return ref

        try:
            validate_context(context_now(), scope['context'])
            save('begin', first={k:dict(api=first[k]['api'], raw_ref=first[k]['raw_ref'],
                before_clock=first[k]['before_clock'], after_clock=first[k]['after_clock'],
                packet=first[k]['packet']) for k in ('root', 'link')},
                R0=arrays['root'], L0=arrays['link'], first_comparison=result['first_comparison'],
                sample_before=original_sample, sample_sha256=original_digest,
                source_state='PENDING_ORIGINAL_GUARDS')
            result['buffers_before'] = buffer_snapshot(original_buffers, arrays)
            save('buffer', when='BEFORE_EXTRA_READS', evidence=result['buffers_before'])
            for kind, read in (('link', read_link), ('root', read_root)):
                before = validate_context(context_now(), scope['context'])
                save('attempt', kind=kind, api=APIS[kind], before_context=before)
                result['counts'][kind]['attempted'] += 1
                try:
                    raw = read()
                except Exception:
                    result['counts'][kind]['exception'] += 1
                    raise
                result['counts'][kind]['returned'] += 1
                copied, packet = diagnostic_snapshot(raw)
                returned_copies[kind] = copied
                evidence = dict(api=APIS[kind], packet=packet, before_context=plain(before),
                    after_context={'status':'UNKNOWN', 'reason':'not yet obtained'},
                    context_validation='NOT_YET_VALIDATED', array_validation='NOT_YET_VALIDATED')
                result['repeats'][kind] = evidence
                save('returned', kind=kind, evidence=evidence, counts=result['counts'])
                after = context_now()
                evidence['after_context'] = plain(after)
                save('context', kind=kind, after_context=after)
                validate_context(after, scope['context'])
                evidence['context_validation'] = 'VALID'
                checked_array(copied, kind)
                evidence['array_validation'] = 'VALID'
                copied_repeats[kind] = copied
            result['context_valid'] = True
            result['comparisons'] = compare_values(arrays['root'], arrays['link'],
                index=scope['mapping']['root_body_index'],
                r1=copied_repeats.get('root'), l1=copied_repeats.get('link'))
            result['buffers_after'] = buffer_snapshot(original_buffers, arrays)
            result['original_sample_unchanged'] = sample_digest(sample) == original_digest
            if not result['original_sample_unchanged']:
                raise RereadEvidenceError('Original business sample changed during diagnostic')
            validate_context(context_now(), scope['context'])
            result['transaction_status'] = 'COMPLETE'
            save('end', comparisons=result['comparisons'], buffers_after=result['buffers_after'],
                original_sample_unchanged=True, sample_after_sha256=sample_digest(sample),
                counts=result['counts'], context_valid=True)
        except Exception as exc:
            result['transaction_status'] = 'PARTIAL'
            result['context_valid'] = False
            result['original_sample_unchanged'] = sample_digest(sample) == original_digest
            # Only already copied CPU values are examined on failure. A valid
            # single return remains useful evidence, without acquiring another
            # getter or claiming that its context was validated.
            numerical = {}
            result['return_status'] = {}
            for kind in ('link', 'root'):
                if kind not in returned_copies:
                    result['return_status'][kind] = ('NATIVE_OR_PORT_EXCEPTION'
                        if result['counts'][kind]['exception'] else 'NOT_RUN_OR_COPY_UNAVAILABLE')
                    continue
                try:
                    numerical[kind] = checked_array(returned_copies[kind], kind)
                    result['return_status'][kind] = ('VALIDATED_RETURN'
                        if result['repeats'][kind]['context_validation'] == 'VALID'
                        else 'CONTEXT_UNVERIFIED_RETURN')
                except RereadEvidenceError:
                    result['return_status'][kind] = 'INVALID_RETURN'
            result['comparisons'] = compare_values(arrays['root'], arrays['link'],
                index=scope['mapping']['root_body_index'],
                r1=numerical.get('root'), l1=numerical.get('link'))
            result['comparison_domain'] = 'CPU_RECOMPUTED_FROM_ALREADY_COPIED_VALUES_NO_SOURCE_QUALIFICATION'
            # Never inspect a retained native return object after a failed or
            # uncertain context/native call. Previously captured evidence stays.
            if 'buffers_after' not in result:
                result['buffers_after'] = {kind:dict(status='UNKNOWN',
                    reason='not accessed after diagnostic failure or uncertain context') for kind in ('link', 'root')}
            result['error'] = dict(type=type(exc).__name__, message=str(exc),
                category=getattr(exc, 'category', 'ROOT_BODY_TWIST_REREAD_INCONCLUSIVE'))
            try:
                save('error', error=result['error'], counts=result['counts'],
                    returned_kinds=list(result['repeats']),
                    return_status=result['return_status'], comparisons=result['comparisons'],
                    comparison_domain=result['comparison_domain'], buffers_after=result['buffers_after'],
                    original_sample_unchanged=result['original_sample_unchanged'],
                    sample_after_sha256=sample_digest(sample),
                    original_guard='NOT_RUN_BY_DIAGNOSTIC')
            except Exception as recording_error:
                result['error_recording_error'] = dict(type=type(recording_error).__name__, message=str(recording_error))
        self.last_result = copy.deepcopy(result)
        return result

    def summary(self):
        if self.last_result is None:
            return dict(schema=SCHEMA, used=self.used, triggered=False, transaction_status='NOT_RUN')
        value = self.last_result
        return dict(schema=SCHEMA, used=self.used, **{key:copy.deepcopy(value[key]) for key in
            ('triggered', 'transaction_status', 'reason', 'counts', 'refs', 'error',
             'context_valid', 'original_sample_unchanged')})
