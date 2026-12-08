import asyncio
import threading

import pytest
from conftest import FakeAudioService
from fastapi import FastAPI

from app.core.events import SensorSource
from app.core.sensor_state import AUDIO_SENSOR_ID, SensorStatus


def test_lifespan_releases_bridge_subscriptions_and_service(
    audio_app: FastAPI, fake_audio: FakeAudioService, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def run() -> None:
        loop_thread = threading.get_ident()
        start, stop = fake_audio.start, fake_audio.stop

        def start_off_loop() -> None:
            assert threading.get_ident() != loop_thread
            start()

        def stop_off_loop() -> None:
            assert threading.get_ident() != loop_thread
            assert not audio_app.state.dispatcher.accepting
            stop()

        monkeypatch.setattr(fake_audio, "start", start_off_loop)
        monkeypatch.setattr(fake_audio, "stop", stop_off_loop)
        async with audio_app.router.lifespan_context(audio_app):
            assert audio_app.state.audio_service is fake_audio and fake_audio.is_running
            dispatcher = audio_app.state.dispatcher
            subscription = dispatcher.subscribe()
            fake_audio.send("first")
            event = await asyncio.wait_for(subscription.get(), 3)
            assert event.event_id == "first" and event.published_at >= event.occurred_at
            bridge = next(
                task
                for task in asyncio.all_tasks()
                if task.get_name() == "audio-event-bridge"
            )
            waiting = asyncio.create_task(subscription.get())

        assert not fake_audio.is_running and fake_audio.stopped
        assert audio_app.state.audio_service is None
        assert bridge.done() and dispatcher.stats.subscribers == 0
        with pytest.raises(asyncio.QueueShutDown):
            await asyncio.wait_for(waiting, 3)
        state = audio_app.state.sensor_store.get(SensorSource.AUDIO, AUDIO_SENSOR_ID)
        assert state.status is SensorStatus.STOPPED and state.latest is event

    asyncio.run(run())


def test_startup_failure_stops_partially_initialized_service(
    audio_app: FastAPI, fake_audio: FakeAudioService
) -> None:
    fake_audio.start_error = OSError("failed to start audio")

    async def run() -> None:
        with pytest.raises(OSError, match="failed to start audio"):
            async with audio_app.router.lifespan_context(audio_app):
                pytest.fail("Startup should fail")
        assert fake_audio.stopped and audio_app.state.audio_service is None
        assert not audio_app.state.dispatcher.accepting
        assert all(
            task.get_name() != "audio-event-bridge" for task in asyncio.all_tasks()
        )

    asyncio.run(run())


def test_stop_failure_still_releases_async_resources(
    audio_app: FastAPI, fake_audio: FakeAudioService
) -> None:
    fake_audio.stop_error = OSError("failed to stop audio")

    async def run() -> None:
        with pytest.raises(OSError, match="failed to stop audio"):
            async with audio_app.router.lifespan_context(audio_app):
                subscriber = audio_app.state.dispatcher.subscribe()
        await asyncio.wait_for(subscriber.wait_closed(), 3)
        assert audio_app.state.audio_service is None
        assert all(
            task.get_name() != "audio-event-bridge" for task in asyncio.all_tasks()
        )

    asyncio.run(run())
