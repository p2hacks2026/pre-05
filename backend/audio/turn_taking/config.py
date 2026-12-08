from __future__ import annotations

from dataclasses import dataclass, field

from pydantic import BaseModel, ConfigDict, Field

from .models import (
    FEATURE_ADJECTIVE_END,
    FEATURE_AUXILIARY_END,
    FEATURE_BACKCHANNEL,
    FEATURE_CONTINUATION,
    FEATURE_FILLER,
    FEATURE_FINAL_PARTICLE,
    FEATURE_NOUN_END,
    FEATURE_POLITE_END,
    FEATURE_QUESTION,
    FEATURE_VERB_END,
)


@dataclass
class DetectorConfig:
    threshold: float = 0.60
    exclude_fillers: bool = True
    exclude_backchannels: bool = True


class FeatureWeights(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)

    noun_end: float = Field(default=0.60, ge=-1, le=1)
    verb_end: float = Field(default=0.70, ge=-1, le=1)
    adjective_end: float = Field(default=0.70, ge=-1, le=1)
    auxiliary_end: float = Field(default=0.70, ge=-1, le=1)
    polite_end: float = Field(default=0.80, ge=-1, le=1)
    final_particle: float = Field(default=0.20, ge=-1, le=1)
    question: float = Field(default=0.30, ge=-1, le=1)
    continuation: float = Field(default=-0.40, ge=-1, le=1)
    backchannel: float = Field(default=-0.50, ge=-1, le=1)
    filler: float = Field(default=-0.60, ge=-1, le=1)

    def weight_for(self, feature: str) -> float:
        mapping = {
            FEATURE_NOUN_END: self.noun_end,
            FEATURE_VERB_END: self.verb_end,
            FEATURE_ADJECTIVE_END: self.adjective_end,
            FEATURE_AUXILIARY_END: self.auxiliary_end,
            FEATURE_POLITE_END: self.polite_end,
            FEATURE_FINAL_PARTICLE: self.final_particle,
            FEATURE_QUESTION: self.question,
            FEATURE_CONTINUATION: self.continuation,
            FEATURE_BACKCHANNEL: self.backchannel,
            FEATURE_FILLER: self.filler,
        }
        return float(mapping.get(feature, 0.0))


@dataclass
class LinguisticsConfig:
    split_mode: str = "C"

    def __post_init__(self) -> None:
        self.split_mode = self.split_mode.strip().upper()
        if self.split_mode not in ("A", "B", "C"):
            raise ValueError(
                f"Invalid split_mode: {self.split_mode!r}. Expected 'A', 'B', or 'C'."
            )


@dataclass
class TurnConfig:
    detector: DetectorConfig = field(default_factory=DetectorConfig)
    weights: FeatureWeights = field(default_factory=FeatureWeights)
    linguistics: LinguisticsConfig = field(default_factory=LinguisticsConfig)
