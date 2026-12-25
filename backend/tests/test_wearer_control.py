from pathlib import Path
from queue import Queue
from unittest.mock import Mock
from uuid import uuid4

import pytest
from conftest import FakeAudioService
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.models import ControlCommand
from app.main import create_app

_TOKEN_HEADER = {"Authorization": "Bearer test-wearer-operator"}
_WEARER_URL = "/control/hats/hat-first/wearer"


@pytest.fixture
def wearer_app(tmp_path: Path, fake_audio: FakeAudioService) -> FastAPI:
    path = tmp_path / "wearer.toml"
    path.write_text(
        "[audio]\nenabled = true\n"
        "[fusion]\nenabled = true\n"
        "[decision]\nenabled = true\ncooldown_ms = 0\n"
        '[control]\nenabled = true\ntarget_hat_id = "hat-first"\n'
        'additional_target_hat_ids = ["hat-second", "hat-second"]\n',
        encoding="utf-8",
    )
    return create_app(path)


def test_wearer_speech_only_suppresses_its_own_websocket_command(
    wearer_app: FastAPI,
    fake_audio: FakeAudioService,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("PICON_WEARER_ADMIN_TOKEN", "test-wearer-operator")
    play = Mock()
    monkeypatch.setattr("app.transport.websocket.playSound", play)
    commands: Queue[tuple[str, ControlCommand]] = Queue()
    with (
        TestClient(wearer_app) as client,
        client.websocket_connect("/ws/control/hat-first") as first,
        client.websocket_connect("/ws/control/hat-second") as second,
        client.websocket_connect("/ws/audio") as audio_client,
    ):
        transport = wearer_app.state.control_transport
        enqueue = transport.enqueue

        def record_command(event_id: str, command: ControlCommand) -> None:
            enqueue(event_id, command)
            commands.put_nowait((event_id, command))

        monkeypatch.setattr(transport, "enqueue", record_command)
        sample = fake_audio.send("sample", turn_score=0.4)
        assert audio_client.receive_json()["payload"]["utterance_id"] == "sample"
        registration = client.put(
            _WEARER_URL, headers=_TOKEN_HEADER, json={"utterance_id": "sample"}
        )
        assert registration.status_code == 200
        assert registration.json() == {
            "speaker_session_id": sample.speaker_session_id,
            "cluster_key": "c1",
        }

        fake_audio.send("wearer", speaker_id="person2")
        event_id, command = commands.get(timeout=3)
        assert event_id == "wearer"
        assert command.hat_id == "hat-second"
        assert second.receive_json() == command.model_dump()
        assert play.call_count == 1
        assert "hat_id=hat-first speaker_id=person2 wearer_match=match" in caplog.text
        assert "wearer_suppressed=True reason=wearer_speech" in caplog.text

        fake_audio.send("visitor", speaker_id="person1", cluster_key="c2")
        assert audio_client.receive_json()["payload"]["utterance_id"] == "wearer"
        assert audio_client.receive_json()["payload"]["utterance_id"] == "visitor"
        for hat_id, socket in (("hat-first", first), ("hat-second", second)):
            event_id, command = commands.get(timeout=3)
            assert (event_id, command.hat_id) == ("visitor", hat_id)
            assert socket.receive_json() == command.model_dump()

        second_registration = client.put(
            "/control/hats/hat-second/wearer",
            headers=_TOKEN_HEADER,
            json={"utterance_id": "visitor"},
        )
        assert second_registration.status_code == 200
        fake_audio.send("second-wearer", speaker_id="person1", cluster_key="c2")
        assert audio_client.receive_json()["event_id"] == "second-wearer"
        event_id, command = commands.get(timeout=3)
        assert (event_id, command.hat_id) == ("second-wearer", "hat-first")
        assert first.receive_json() == command.model_dump()

        fake_audio.speaker_session_id = uuid4().hex
        stale = client.put(
            _WEARER_URL, headers=_TOKEN_HEADER, json={"utterance_id": "second-wearer"}
        )
        assert stale.status_code == 409
        fake_audio.send("new-session")
        for hat_id, socket in (("hat-first", first), ("hat-second", second)):
            event_id, command = commands.get(timeout=3)
            assert (event_id, command.hat_id) == ("new-session", hat_id)
            assert socket.receive_json() == command.model_dump()
        assert commands.empty()


def test_wearer_registration_requires_operator_and_current_observed_speech(
    wearer_app: FastAPI,
    fake_audio: FakeAudioService,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PICON_WEARER_ADMIN_TOKEN", raising=False)
    sample = {"utterance_id": "sample"}
    with TestClient(wearer_app) as client:
        assert (
            client.put(_WEARER_URL, headers=_TOKEN_HEADER, json=sample).status_code
            == 404
        )
        monkeypatch.setenv("PICON_WEARER_ADMIN_TOKEN", "test-wearer-operator")
        assert client.put(_WEARER_URL, json=sample).status_code == 401
        assert client.delete(_WEARER_URL).status_code == 401
        assert (
            client.put(_WEARER_URL, headers=_TOKEN_HEADER, json=sample).status_code
            == 404
        )
        with (
            client.websocket_connect("/ws/control/hat-first") as previous,
            client.websocket_connect("/ws/audio") as audio_client,
        ):

            def register(utterance_id: str) -> int:
                return client.put(
                    _WEARER_URL,
                    headers=_TOKEN_HEADER,
                    json={"utterance_id": utterance_id},
                ).status_code

            assert register("sample") == 409
            fake_audio.send(
                "unknown", speaker_id=None, cluster_key=None, turn_score=0.4
            )
            assert audio_client.receive_json()["event_id"] == "unknown"
            assert register("unknown") == 409
            fake_audio.send("sample", turn_score=0.4)
            assert audio_client.receive_json()["event_id"] == "sample"
            assert register("unknown") == 409
            assert register("sample") == 200
            assert client.delete(_WEARER_URL, headers=_TOKEN_HEADER).status_code == 204
            assert wearer_app.state.hat_store.get("hat-first").wearer is None
            assert register("sample") == 200
            with client.websocket_connect("/ws/control/hat-first"):
                with pytest.raises(WebSocketDisconnect) as closed:
                    previous.receive_json()
                assert closed.value.code == 4001
                assert wearer_app.state.hat_store.get("hat-first").wearer is None
