from typing import Annotated

from fastapi import Depends, Request

from app.storage.memory import MemoryStore


def get_store(request: Request) -> MemoryStore:
    return request.app.state.store


Store = Annotated[MemoryStore, Depends(get_store)]
