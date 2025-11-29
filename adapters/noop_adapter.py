import uuid

from adapters.base_adapter import BaseSTTAdapter

class NoopAdapter(BaseSTTAdapter):
    """
    Adapter to be used as a default case.
    It's not meant to do anything else than signaling possible issue.
    """

    async def stream_transcription(self):
        yield {
            "id": str(uuid.uuid4()),
            "type": "final",
            "text": "I'm a noop service. You probably passed wrong service type"
        }

    def push_audio(self, chunk: bytes):
        pass

    def end_stream(self):
        pass
