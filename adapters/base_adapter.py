import abc
from typing import AsyncGenerator


class BaseSTTAdapter(abc.ABC):
    @abc.abstractmethod
    async def stream_transcription(self) -> AsyncGenerator[dict, None]:
        """Async generator yielding events of the universal json schema."""
        raise NotImplementedError

    @abc.abstractmethod
    def push_audio(self, chunk: bytes):
        """Receive raw audio bytes."""
        raise NotImplementedError

    @abc.abstractmethod
    def end_stream(self):
        """Signal that no more audio will arrive."""
        raise NotImplementedError
