"""Independent two-App/1800-second ledger on the existing owned supervisor."""
import supervise_cr12_carrier_poisson_reference as shared
from supervise_cr12_mounted_transfer import main as mounted_main


def configure():
    shared.configure_root_body_twist_reread()
    return shared


def main(): return mounted_main(configure_callback=configure)


if __name__ == '__main__': raise SystemExit(main())
