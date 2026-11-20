"""One explicitly authorized Layout-B probe using the existing owned App entry."""
from run_cr12_shared_speed_margin import main

if __name__=='__main__':
    import argparse,json
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--preflight')
    args,_=parser.parse_known_args()
    selection='layout-b-m3n50-probe'
    if args.preflight:
        from pathlib import Path
        selection=json.loads(Path(args.preflight).read_text(encoding='utf-8'))['observation_selection']
    if selection not in ('layout-b-m3n50-probe','layout-b-m3n50-first-requests','layout-b-m3n50-reselected-first-requests','layout-b-m3n50-controlled-first-requests','layout-b-m3n50-controlled-short120','layout-b-m3n50-controlled-long27000','layout-b-m3n50-controlled-goal-complete','layout-b-m3n50-tracking-diagnostic-4320'):
        raise ValueError('Layout-B entry requires its explicit frozen selection')
    raise SystemExit(main(selection=selection))
