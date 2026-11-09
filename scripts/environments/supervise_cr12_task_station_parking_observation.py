"""Independent two-App/1800-second ledger over the unchanged owned loop."""
import supervise_cr12_carrier_poisson_reference as shared
from supervise_cr12_mounted_transfer import main as mounted_main

def configure():
    shared.configure_task_station_parking_observation()
    return shared

def main():return mounted_main(configure_callback=configure)

if __name__=='__main__':raise SystemExit(main())
