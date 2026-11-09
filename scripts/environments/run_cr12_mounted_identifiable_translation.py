"""Approved private 2 mm mounted translation through the existing owned loop."""
import _cr12_identifiable_translation_contract as contract
import run_cr12_mounted_transfer as mounted
from run_cr12_mounted_drive_evidence import preplay_evidence


def run_translation(args, frozen, recorder, app, resources):
    from _cr12_identifiable_translation_adapter import IdentifiableTranslationNumpyAdapter
    from _cr12_identifiable_translation_runtime import IdentifiableTranslationRuntime
    def runtime_type(**kwargs):
        return IdentifiableTranslationRuntime(**kwargs, candidate_contract=contract,
            evidence_prefix=resources['journal'].snapshot_prefix,
            stop_intent=recorder.note_stop_intent, lifecycle_mark=recorder.mark)
    return mounted.run_mounted(args, frozen, recorder, app, resources,
        candidate_contract=contract, runtime_type=runtime_type,
        adapter_type=IdentifiableTranslationNumpyAdapter, preplay_hook=preplay_evidence)


def main(argv=None):
    from _cr12_identifiable_translation_supervision import validate_frozen
    from _cr12_compact_closeout_io import CompactRecorder
    return mounted.main(argv, candidate_contract=contract, validator=validate_frozen,
        runner=run_translation, recorder_type=CompactRecorder)


if __name__ == '__main__':
    raise SystemExit(main())
