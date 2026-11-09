"""One explicitly selected long route; the old mutation port is unchanged."""
from __future__ import annotations

from _cr12_identifiable_translation_adapter import IdentifiableTranslationNumpyAdapter


class TaskStationPlanarNumpyAdapter(IdentifiableTranslationNumpyAdapter):
    def __init__(self, *args, sample_limit=1027, compact_evidence=True, **kwargs):
        if sample_limit != 1027 or compact_evidence is not True:
            raise ValueError('Task station route requires its explicit compact 1027-source limit')
        # The old constructor and all one-use carrier scope / ActualOnly checks
        # remain unchanged. Only this private subclass accepts the larger limit.
        super().__init__(*args, sample_limit=95, compact_evidence=True, **kwargs)
        self.sample_limit = sample_limit
