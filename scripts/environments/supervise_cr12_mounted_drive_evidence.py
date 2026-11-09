"""Three-App independent drive-evidence ledger over the original role closeout."""
import supervise_cr12_mounted_transfer as previous
import supervise_cr12_carrier_poisson_reference as shared


def configure():
    shared.configure_mounted_drive_evidence()
    return shared


def main():return previous.main(configure_callback=configure)


if __name__=='__main__':raise SystemExit(main())
