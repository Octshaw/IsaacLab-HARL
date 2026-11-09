"""Write one new CPU preflight; never create an attempt, private config or App."""
from __future__ import annotations
import argparse
import importlib.util
import json
from pathlib import Path

path = Path(__file__).with_name('supervise_cr12_handover_video.py')
spec = importlib.util.spec_from_file_location('_video_preflight_tools', path)
supervisor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(supervisor)


def prepare(attempt, cpu_path):
    if attempt not in ('attempt_01', 'attempt_02'): raise ValueError('Two App slots only')
    output = supervisor.OUTPUT_ROOT/'repro'/('preflight_'+attempt+'.json')
    if output.exists(): raise FileExistsError('Existing preflight cannot be overwritten')
    if (supervisor.OUTPUT_ROOT/attempt).exists(): raise FileExistsError('Cannot prepare over an existing attempt')
    cpu_path = Path(cpu_path).resolve()
    if not cpu_path.is_relative_to(supervisor.OUTPUT_ROOT/'repro'):
        raise ValueError('Only current-topic CPU evidence may authorize this observation')
    cpu = supervisor.strict_json(cpu_path)
    checks = cpu.get('checks')
    if (cpu.get('all_passed') is not True or not isinstance(checks, dict)
            or not supervisor.REQUIRED_CHECKS <= checks.keys() or any(v is not True for v in checks.values())):
        raise ValueError('Complete actual targeted CPU evidence is required')
    if supervisor.current_head() != supervisor.ACCEPTED_HEAD: raise ValueError('Accepted HEAD changed')
    code = {name: supervisor.sha256(supervisor.REPO_ROOT/name) for name in sorted(supervisor.required_code_paths())}
    data = dict(task=supervisor.TASK, attempt=attempt, created_at=supervisor.now(), all_passed=True,
        checks=checks, accepted_head=supervisor.ACCEPTED_HEAD, code_sha256=code,
        cpu_evidence=dict(path=cpu_path.relative_to(supervisor.REPO_ROOT).as_posix(), sha256=supervisor.sha256(cpu_path)),
        frozen_contract_sha256=code[supervisor.PROFILE_PATH],
        encoder=dict(path=str(supervisor.FFMPEG), sha256=supervisor.sha256(supervisor.FFMPEG)),
        scope='Observation inputs only; committed business completion and asset checks reused unchanged',
        no_app_started=True, no_attempt_created=True)
    with output.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2); stream.write('\n')
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt', choices=('attempt_01', 'attempt_02'), required=True)
    parser.add_argument('--cpu-evidence', type=Path, required=True)
    args = parser.parse_args()
    print(prepare(args.attempt, args.cpu_evidence))


if __name__ == '__main__':
    main()
