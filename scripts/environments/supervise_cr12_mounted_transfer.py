"""Conditional mounted probe sharing the carrier transfer owned-process ledger."""
import argparse
import json
import os
from pathlib import Path
import sys

import supervise_cr12_carrier_poisson_reference as shared


def configure():
    shared.configure_mounted_transfer()
    return shared


def main(*,configure_callback=configure,argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--attempt',type=int,required=True)
    action=parser.add_mutually_exclusive_group()
    action.add_argument('--prepare',action='store_true')
    action.add_argument('--reconcile',action='store_true')
    parser.add_argument('--preflight-input',type=Path)
    args=parser.parse_args(argv);s=configure_callback();s.attempt_path(args.attempt)
    if (os.name!='nt' or Path.cwd().resolve()!=s.ROOT
            or Path(sys.executable).resolve()!=(s.owned.ENV_PREFIX/'python.exe').resolve() or sys.flags.utf8_mode!=1):
        raise RuntimeError('Fixed Windows environment, cwd and UTF8 required')
    if args.prepare:
        if args.preflight_input is None:parser.error('--prepare needs --preflight-input')
        s.prepare_attempt(args.attempt,s.owned.read_json(args.preflight_input))
        print(json.dumps(dict(prepared=True,attempt=args.attempt,process_created=False)))
        return 0
    if args.preflight_input is not None:parser.error('--preflight-input belongs only to prepare')
    if args.reconcile:
        result=s.reconcile_attempt(args.attempt);print(json.dumps(result,allow_nan=False))
        return 0 if result['advance_allowed'] else 1
    return s.supervise(args.attempt)


if __name__=='__main__':raise SystemExit(main())
