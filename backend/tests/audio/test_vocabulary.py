import tomllib
from pathlib import Path

import pytest

from audio.turn_taking.vocabulary import (
    DEFAULT_VOCABULARY_PATH,
    REQUIRED_CATEGORIES,
    load_vocabulary,
)


def test_load_vocabulary_from_another_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    vocabulary = load_vocabulary()

    assert set(vocabulary) == set(REQUIRED_CATEGORIES)
    assert "どう" in vocabulary["interrogative_words"]


@pytest.mark.parametrize(
    ("content", "error", "reason"),
    [
        (None, FileNotFoundError, "No such file"),
        ("[vocabulary", tomllib.TOMLDecodeError, "table declaration"),
        ("vocabulary = []", ValueError, "table is required"),
        ("[vocabulary]", ValueError, "final_particle_surfaces is required"),
        ('[vocabulary]\nfinal_particle_surfaces = "ね"', ValueError, "array"),
        ("[vocabulary]\nfinal_particle_surfaces = [1]", ValueError, "array"),
        ('[vocabulary]\nfinal_particle_surfaces = [" "]', ValueError, "nonblank"),
        (
            '[vocabulary]\nfinal_particle_surfaces = ["ね", "ね"]',
            ValueError,
            "duplicate",
        ),
    ],
)
def test_invalid_vocabulary_is_logged(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    content: str | None,
    error: type[Exception],
    reason: str,
) -> None:
    path = tmp_path / DEFAULT_VOCABULARY_PATH.name
    if content is not None:
        path.write_text(content, encoding="utf-8")

    with pytest.raises(error):
        load_vocabulary(path)

    assert str(path) in caplog.text
    assert reason in caplog.text


def test_unreadable_vocabulary_is_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with pytest.raises(OSError):
        load_vocabulary(tmp_path)

    assert str(tmp_path) in caplog.text
