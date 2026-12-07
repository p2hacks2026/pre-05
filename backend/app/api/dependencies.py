from typing import cast

from fastapi import Request

from app.core.state import HatStateStore


def get_hat_store(request: Request) -> HatStateStore:
    return cast(HatStateStore, request.app.state.hat_store)
