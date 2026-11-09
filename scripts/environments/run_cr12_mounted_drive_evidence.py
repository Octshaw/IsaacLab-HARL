"""Explicit read-only drive evidence; no motion promotion path."""
import copy
import run_cr12_mounted_transfer as mounted
import _cr12_mounted_drive_contract as contract


def preplay_evidence(stage, demo, runtime):
    from _cr12_mounted_drive_capture import capture_preplay_composed
    context=dict(copy.deepcopy(runtime.identity),phase='STOPPED_PREPLAY',playing=False,play_generation=0)
    snapshot=capture_preplay_composed(stage,demo.context['info'],context=context)
    runtime.set_preplay_evidence(snapshot)
    return snapshot


def run_evidence(*args):
    from _cr12_mounted_drive_capture import DriveEvidenceNumpyAdapter
    from _cr12_mounted_drive_runtime import MountedDriveEvidenceRuntime
    return mounted.run_mounted(*args,candidate_contract=contract,runtime_type=MountedDriveEvidenceRuntime,
        adapter_type=DriveEvidenceNumpyAdapter,preplay_hook=preplay_evidence)


def main(argv=None):
    from _cr12_mounted_drive_supervision import validate_frozen
    return mounted.main(argv,candidate_contract=contract,validator=validate_frozen,runner=run_evidence)


if __name__=='__main__':raise SystemExit(main())
