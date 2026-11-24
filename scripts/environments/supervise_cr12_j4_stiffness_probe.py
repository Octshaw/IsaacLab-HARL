"""R6 single-attempt arms on the original mounted Windows Job supervisor."""
import argparse
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import run_cr12_j4_stiffness_probe as hold
import supervise_cr12_isolated_drive_probe as isolated_owner
import supervise_cr12_mounted_transfer as entry
import _cr12_isolated_drive_supervision as old


def read_arm(attempt):
    rows, posts, pres, contacts = [], [], [], []
    params = admission = None
    with (attempt/'probe_trace.jsonl').open(encoding='utf8') as stream:
        for line in stream:
            event = json.loads(line)
            name = event['event']
            if name == 'r6_hold':
                rows.append(event)
            elif name == 'r6_native_parameters':
                params = event
            elif name == 'mounted_parameter_admission':
                admission = event['evidence']
            elif name in ('physics_pre', 'physics_post'):
                (pres if name == 'physics_pre' else posts).append(event['clock'])
            elif name == 'r6_contacts':
                contacts.append(event)
    return rows, pres, posts, params, admission, contacts


def review_arm(attempt):
    rows, pres, posts, params, admission, contacts = read_arm(attempt)
    frozen = json.loads((attempt/'preflight.json').read_bytes())
    common, cfg = frozen['common'], frozen['settings']
    assert rows and params and admission
    first = rows[0]['clock']
    assert len(pres) == len(posts) <= 722
    assert [r['post_count'] for r in posts] == list(range(1, len(posts)+1))
    assert len(rows) == 721 and first[0] <= 2 and len(contacts) == 720
    assert [r['clock'] for r in contacts] == [r['clock'] for r in rows[1:]]
    for i, row in enumerate(rows):
        clock = row['clock']
        assert row['interval'] == i and clock[0] == first[0]+i
        assert clock[1] == posts[clock[0]-1]['completed_time_s']
        assert abs(clock[1]-first[1]-i/120.) < 1e-6
        sample = row['sample']
        assert np.array_equal(sample['q_target'], np.float32(common['q_target']))
        assert np.array_equal(sample['v_target'], np.zeros(6))
        assert np.array_equal(np.subtract(sample['q'], sample['q_target']), sample['error'])
    assert np.array_equal(rows[0]['sample']['q'], np.float32(common['q']))
    assert max(map(abs, rows[0]['sample']['dq'])) <= 1e-7
    assert np.allclose(admission['joints']['get_dof_stiffnesses'], cfg[frozen['arm']])
    return dict(verified=True, complete=True, first=first, last=rows[-1]['clock'], sample_count=len(rows),
                completed_physics=len(posts), parameters_and_identity=True)


def completion_checks(result, outer, attempt, *, shared):
    from _cr12_role_aware_closeout import summarize_closeout
    attempt = Path(attempt)
    try:
        review = review_arm(attempt)
    except Exception as exc:
        review = dict(verified=False, complete=False, error=repr(exc))
    (attempt/'r6_independent_review.json').write_text(json.dumps(review, indent=2), encoding='utf8')
    frozen = json.loads((attempt/'preflight.json').read_bytes())
    roles = [json.loads(line) for line in (attempt/'process_roles.jsonl').read_text().splitlines()]
    checks = dict(verified=review['verified'], frozen_inputs=outer.get('frozen_inputs_unchanged') is True,
                  no_source_failure=(result.get('runtime') or {}).get('first_failure') is None and not result.get('failures'))
    close = summarize_closeout(result, outer, outer.get('owned_process_exit_records') or [], roles,
        policy=frozen['closeout_policy'], helper_images=frozen['helper_images'], experiment_pass=all(checks.values()))
    return dict(checks=checks, protocol_records=review, native_capture_audit=dict(scope='NOT_REQUESTED'), role_aware_closeout=close)


def configure(arm):
    selected = hold.contract(arm)
    shared = isolated_owner.configure(selected.OUTPUT)
    def validate(f, index=None):
        hold.validate(f, index)
        assert arm == f['arm']
    def admit(index, frozen, state, *, shared):
        assert index == 1 and not state
        validate(frozen, index)
    shared.CANDIDATE = selected.CANDIDATE
    helper = SimpleNamespace(ENTRY=hold.ENTRY, REQUIRED=old.REQUIRED | {hold.ENTRY, 'scripts/environments/supervise_cr12_j4_stiffness_probe.py'},
        contract=selected, validate_frozen=validate, admit_case=admit, same_execution=old.same_execution,
        outcome=old.outcome, completion_checks=completion_checks)
    shared.transfer_helpers = lambda candidate=None: helper
    return shared


if __name__ == '__main__':
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--arm', choices=('K0', 'K1'), required=True)
    args, remaining = parser.parse_known_args()
    raise SystemExit(entry.main(configure_callback=lambda: configure(args.arm), argv=remaining))
