from __future__ import annotations

from .analyzer import MorphologicalAnalyzer
from .classifier import UtteranceClassifier
from .config import TurnConfig
from .models import (
    BASE_ENDING_FEATURES,
    MODIFIER_FEATURES,
    ClassificationResult,
    TurnDetectionResult,
    Utterance,
)


def compute_turn_score(
    features: list[str],
    config: TurnConfig,
) -> float:
    """言語的特徴のリストからターン終了候補スコア（0.0〜1.0）を計算する。

    同一の文法的基礎特徴（体言止め・動詞/形容詞/助動詞終止形・丁寧表現）は
    重複加算せず最大値を基礎スコアとし、終助詞・疑問・継続・相づち・フィラーを
    加減点として反映する。
    """
    weights = config.weights
    base_weights = [
        weights.weight_for(feat) for feat in features if feat in BASE_ENDING_FEATURES
    ]
    base_score = max(base_weights) if base_weights else 0.0

    modifier_score = sum(
        weights.weight_for(feat) for feat in features if feat in MODIFIER_FEATURES
    )

    raw_score = base_score + modifier_score
    return max(0.0, min(1.0, round(raw_score, 6)))


def decide_turn_candidate(
    score: float,
    classification: ClassificationResult,
    is_valid: bool,
    config: TurnConfig,
) -> bool:
    """スコアおよび除外ルールからターン終了候補かどうかを判定する。"""
    if not is_valid:
        return False
    if config.detector.exclude_fillers and classification.is_filler:
        return False
    if config.detector.exclude_backchannels and classification.is_backchannel:
        return False
    return score >= config.detector.threshold


class TurnTakingDetector:
    """発話単位で形態素解析・特徴分類・ターン終了候補判定を行うパイプライン"""

    def __init__(
        self,
        config: TurnConfig,
        analyzer: MorphologicalAnalyzer | None = None,
        classifier: UtteranceClassifier | None = None,
    ) -> None:
        self.config = config
        self.analyzer = analyzer or MorphologicalAnalyzer(
            split_mode=config.linguistics.split_mode
        )
        self.classifier = classifier or UtteranceClassifier()

    def detect(
        self,
        utterance: Utterance,
        detection_latency_ms: float | None = None,
    ) -> TurnDetectionResult:
        analysis = self.analyzer.analyze(utterance.text)
        classification = self.classifier.classify(analysis)
        score = compute_turn_score(classification.features, self.config)
        is_candidate = decide_turn_candidate(
            score=score,
            classification=classification,
            is_valid=utterance.is_valid,
            config=self.config,
        )
        return TurnDetectionResult(
            utterance=utterance,
            analysis=analysis,
            classification=classification,
            score=score,
            is_turn_candidate=is_candidate,
            detection_latency_ms=detection_latency_ms,
        )
