"""Independent three-App budget over the existing owned-process supervisor."""
import supervise_cr12_carrier_poisson_reference as shared
from supervise_cr12_mounted_transfer import main as mounted_main


def configure():
    shared.configure_task_station_acceleration_diagnostic()
    return shared


def main():
    return mounted_main(configure_callback=configure)


if __name__ == '__main__':
    raise SystemExit(main())
