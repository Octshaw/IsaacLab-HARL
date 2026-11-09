"""At most two serial Apps / 1800 seconds on the existing owned supervisor."""
import supervise_cr12_carrier_poisson_reference as shared
from supervise_cr12_mounted_transfer import main as mounted_main


def configure():
    shared.configure_sleep_off_intervention()
    return shared


def main():return mounted_main(configure_callback=configure)


if __name__=='__main__':raise SystemExit(main())
