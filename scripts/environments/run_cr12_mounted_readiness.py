"""Explicit new readiness profile; original startup and owned lifecycle retained."""
import run_cr12_mounted_transfer as mounted
import _cr12_mounted_readiness_contract as contract

def run_readiness(*args):
    from _cr12_mounted_readiness_adapter import ReadinessNumpyAdapter
    from _cr12_mounted_readiness_runtime import MountedReadinessRuntime
    return mounted.run_mounted(*args,candidate_contract=contract,runtime_type=MountedReadinessRuntime,adapter_type=ReadinessNumpyAdapter)

def main(argv=None):
    from _cr12_mounted_readiness_supervision import validate_frozen
    return mounted.main(argv,candidate_contract=contract,validator=validate_frozen,runner=run_readiness)

if __name__=='__main__':raise SystemExit(main())
