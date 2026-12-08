from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress
from typing import TYPE_CHECKING

from fastapi import FastAPI

from app.config import AppConfig, AudioBridgeConfig
from app.core.dispatcher import EventDispatcher
from app.core.events import SensorSource
from app.core.sensor_state import AUDIO_SENSOR_ID, SensorStateStore, SensorStatus
from audio.config import AudioConfig

if TYPE_CHECKING:
    from audio.service import AudioService

logger = logging.getLogger("app")
_AUDIO = (SensorSource.AUDIO, AUDIO_SENSOR_ID)


def _create_audio_service(config: AudioConfig) -> AudioService:
    from audio.service import AudioService

    return AudioService(config)


async def _run_audio_operation(operation: Callable[[], None]) -> None:
    # Cancellation must not let a background start race with resource cleanup.
    task = asyncio.create_task(asyncio.to_thread(operation))
    try:
        await asyncio.shield(task)
    except asyncio.CancelledError:
        await asyncio.gather(task, return_exceptions=True)
        raise


async def _bridge_audio(
    service: AudioService,
    dispatcher: EventDispatcher,
    store: SensorStateStore,
    config: AudioBridgeConfig,
) -> None:
    try:
        while dispatcher.accepting:
            running = service.is_running
            event = None
            for _ in range(config.max_batch_size):
                event = service.poll_event()
                if event is None:
                    break
                dispatcher.publish(
                    *_AUDIO,
                    event,
                    occurred_at=event.speech_end_t,
                    event_id=event.utterance_id,
                )
            store.set_ingress_drops(*_AUDIO, service.event_queue_dropped)
            if not running and event is None:
                logger.error("Audio service stopped unexpectedly")
                store.set_status(
                    *_AUDIO, SensorStatus.ERROR, error="audio_service_stopped"
                )
                return
            await asyncio.sleep(config.poll_interval_ms / 1000)
    except Exception:
        logger.exception("Audio event bridge failed")
        store.set_status(*_AUDIO, SensorStatus.ERROR, error="audio_bridge_failed")


def initialize_sensor_runtime(application: FastAPI) -> None:
    config: AppConfig = application.state.config
    store = SensorStateStore()
    store.register(*_AUDIO, enabled=config.audio.enabled)
    if config.audio.enabled:
        store.set_status(*_AUDIO, SensorStatus.STOPPED)
    application.state.sensor_store = store
    application.state.dispatcher = EventDispatcher(
        store, config.dispatcher.subscriber_queue_size
    )


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    if not application.state.dispatcher.accepting:
        initialize_sensor_runtime(application)
    config: AppConfig = application.state.config
    store: SensorStateStore = application.state.sensor_store
    dispatcher: EventDispatcher = application.state.dispatcher

    service = None
    bridge = None
    try:
        if config.audio.enabled:
            service = await asyncio.to_thread(_create_audio_service, config.audio)
            await _run_audio_operation(service.start)
            application.state.audio_service = service
            store.set_status(*_AUDIO, SensorStatus.WAITING)
            bridge = asyncio.create_task(
                _bridge_audio(
                    service, dispatcher, store, config.dispatcher.audio_bridge
                ),
                name="audio-event-bridge",
            )
        logger.info("Application started")
        yield
    finally:
        dispatcher.stop_accepting()
        try:
            if service is not None:
                await _run_audio_operation(service.stop)
                store.set_ingress_drops(*_AUDIO, service.event_queue_dropped)
                store.set_status(*_AUDIO, SensorStatus.STOPPED)
        except Exception:
            logger.exception("Audio service cleanup failed")
            store.set_status(*_AUDIO, SensorStatus.ERROR, error="audio_cleanup_failed")
            raise
        finally:
            if bridge is not None:
                bridge.cancel()
                with suppress(asyncio.CancelledError):
                    await bridge
            dispatcher.close()
            application.state.audio_service = None
            logger.info("Application stopped")
