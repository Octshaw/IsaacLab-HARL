"""Explicit sixty-sample passive observation; no motion promotion."""
from functools import partial
import run_cr12_mounted_transfer as mounted
from run_cr12_mounted_drive_evidence import preplay_evidence
import _cr12_mounted_settling_contract as contract


def run_settling(*args):
    from _cr12_mounted_drive_capture import DriveEvidenceNumpyAdapter
    from _cr12_mounted_drive_runtime import MountedDriveEvidenceRuntime
    return mounted.run_mounted(*args,candidate_contract=contract,
        runtime_type=partial(MountedDriveEvidenceRuntime,candidate_contract=contract),
        adapter_type=partial(DriveEvidenceNumpyAdapter,sample_limit=60,compact_evidence=True),
        preplay_hook=preplay_evidence)


def main(argv=None):
    from _cr12_mounted_settling_supervision import validate_frozen
    return mounted.main(argv,candidate_contract=contract,validator=validate_frozen,runner=run_settling)


if __name__=='__main__':raise SystemExit(main())
