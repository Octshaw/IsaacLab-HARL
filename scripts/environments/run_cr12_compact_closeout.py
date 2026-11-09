"""Fresh four-sample native seal/closeout smoke; historical load stays CPU-only."""
from functools import partial
import _cr12_compact_closeout_contract as contract
import run_cr12_mounted_transfer as mounted
from run_cr12_mounted_drive_evidence import preplay_evidence


def run_compact(args,frozen,recorder,app,resources):
    from _cr12_mounted_drive_capture import DriveEvidenceNumpyAdapter
    from _cr12_compact_closeout_runtime import CompactMountedDriveRuntime
    def runtime_type(**kwargs):
        return CompactMountedDriveRuntime(**kwargs,candidate_contract=contract,
            evidence_prefix=resources['journal'].snapshot_prefix,stop_intent=recorder.note_stop_intent,
            lifecycle_mark=recorder.mark)
    return mounted.run_mounted(args,frozen,recorder,app,resources,candidate_contract=contract,
        runtime_type=runtime_type,adapter_type=partial(DriveEvidenceNumpyAdapter,
            sample_limit=contract.SAMPLE_LIMIT,compact_evidence=True),preplay_hook=preplay_evidence)


def main(argv=None):
    from _cr12_compact_closeout_supervision import validate_frozen
    from _cr12_compact_closeout_io import CompactRecorder
    return mounted.main(argv,candidate_contract=contract,validator=validate_frozen,
        runner=run_compact,recorder_type=CompactRecorder)


if __name__=='__main__':raise SystemExit(main())
