"""Owned child selected only by the explicit integrated-demo supervisor profile."""
from run_cr12_shared_speed_margin import main
if __name__=='__main__':
    import argparse,json
    from pathlib import Path
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--output-dir',type=Path,required=True)
    args,_=parser.parse_known_args()
    # Selection only; mounted.main still validates the entire frozen input before App.
    frozen=json.loads((args.output_dir/'preflight.json').read_text(encoding='utf-8'))
    from _cr12_central_camera_check import selected_from_frozen
    raise SystemExit(main(selection=selected_from_frozen(frozen),shared_learning=frozen.get("profile",{}).get("shared_learning") is not None,
        shared_learned_eval=frozen.get('profile',{}).get('shared_learned_eval') is not None))
