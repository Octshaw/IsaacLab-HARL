"""Independent mounted readiness budget, unchanged owned-process supervisor."""
import supervise_cr12_mounted_transfer as previous
import supervise_cr12_carrier_poisson_reference as shared

def configure():
    shared.configure_mounted_readiness()
    return shared

def main():return previous.main(configure_callback=configure)

if __name__=='__main__':raise SystemExit(main())
