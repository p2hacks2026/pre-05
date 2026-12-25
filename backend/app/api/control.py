import logging
from os import getenv
from secrets import compare_digest
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from app.api.dependencies import get_audio_state, get_control_transport, get_hat_store
from app.core.models import HatId, HatState, WearerBinding
from app.core.sensor_state import SensorState
from app.core.state import HatStateStore
from app.transport.websocket import ControlTransport
from audio.models import AudioEvent

router = APIRouter()
logger = logging.getLogger("app.control")
wearer_credentials = HTTPBearer(auto_error=False)


class WearerRegistration(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    utterance_id: str = Field(min_length=1)


async def require_wearer_operator(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(wearer_credentials)
    ],
) -> None:
    token = getenv("PICON_WEARER_ADMIN_TOKEN")
    if not token:
        raise HTTPException(status_code=404, detail="Wearer registration is disabled")
    if credentials is None or not compare_digest(
        credentials.credentials.encode(), token.encode()
    ):
        raise HTTPException(
            status_code=401,
            detail="Wearer operator authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )


def _connected_hat(store: HatStateStore, hat_id: str) -> HatState:
    state = store.get(hat_id)
    if state is None or not state.connected:
        raise HTTPException(status_code=404, detail="Hat is not connected")
    return state


@router.put(
    "/control/hats/{hat_id}/wearer", dependencies=[Depends(require_wearer_operator)]
)
async def register_wearer(
    hat_id: HatId,
    registration: WearerRegistration,
    request: Request,
    hats: Annotated[HatStateStore, Depends(get_hat_store)],
    audio_state: Annotated[SensorState, Depends(get_audio_state)],
) -> WearerBinding:
    hat = _connected_hat(hats, hat_id)
    service = request.app.state.audio_service
    session_id = service.speaker_session_id if service is not None else None
    latest = audio_state.latest
    event = latest.payload if latest is not None else None
    if (
        session_id is None
        or not isinstance(event, AudioEvent)
        or event.utterance_id != registration.utterance_id
        or not event.is_valid
        or not event.speaker_id
        or not event.cluster_key
        or event.speaker_session_id != session_id
    ):
        raise HTTPException(
            status_code=409,
            detail="Select the latest valid utterance in the active speaker session",
        )

    binding = WearerBinding(
        speaker_session_id=session_id, cluster_key=event.cluster_key
    )
    hat.wearer = binding
    hats.update(hat)
    logger.info(
        "Wearer registered hat_id=%s speaker_id=%s utterance_id=%s",
        hat_id,
        event.speaker_id,
        event.utterance_id,
    )
    return binding


@router.delete(
    "/control/hats/{hat_id}/wearer",
    status_code=204,
    dependencies=[Depends(require_wearer_operator)],
)
async def unregister_wearer(
    hat_id: HatId, hats: Annotated[HatStateStore, Depends(get_hat_store)]
) -> None:
    hat = _connected_hat(hats, hat_id)
    hat.wearer = None
    hats.update(hat)
    logger.info("Wearer registration removed hat_id=%s", hat_id)


@router.websocket("/ws/control/{hat_id}")
async def stream_control(
    websocket: WebSocket,
    hat_id: HatId,
    transport: Annotated[ControlTransport | None, Depends(get_control_transport)],
) -> None:
    if transport is None:
        await websocket.close(code=1008)
        return
    await transport.serve(websocket, hat_id)
