import asyncio
import queue
import uuid
from typing import AsyncGenerator
from google.cloud import speech
from adapters.base_adapter import BaseSTTAdapter


class GoogleAdapter(BaseSTTAdapter):
    """Adapter utilizing google cloud speech recognition API."""

    def __init__(self, credentials_json: dict):
        # Store api auth data and initialize API's main class
        self.credentials = credentials_json
        self.client = speech.SpeechClient.from_service_account_info(credentials_json)

        # Prepare queues for audio chunks and transcription results
        self.audio_queue = queue.Queue()
        self.result_queue= asyncio.Queue()

        # Thread to be canceled on stream close
        # (google api is synchronous as opposed to azure so we need some manual checks)
        self.thread_future = None
        self.closed = False


    def push_audio(self, chunk: bytes):
        if not self.closed:
            self.audio_queue.put(chunk)

    def end_stream(self):
        if not self.closed:
            self.closed = True
            # Stop streaming_recognize() by putting None in the stream
            self.audio_queue.put(None)

    def _audio_gen(self):
        """Requests generator - google expects this for audio chunks to be processed continuously"""
        while not self.closed:
            chunk = self.audio_queue.get()
            if chunk is None:
                return
            yield speech.StreamingRecognizeRequest(audio_content=chunk)

    def _worker_thread(self, streaming_config):
        """Recognition entrypoint - meant to be used inside worker thread"""
        try:
            # Retrieve requests generator and use it to get responses generator
            requests = self._audio_gen()
            responses = self.client.streaming_recognize(
                config=streaming_config,
                requests=requests
            )

            # Process responses
            for response in responses:
                if self.closed:
                    break

                if not response.results:
                    continue

                # We are only interested in the best match
                result = response.results[0]
                if not result.alternatives:
                    continue

                text = result.alternatives[0].transcript
                is_final = result.is_final

                asyncio.run(self.result_queue.put({
                    "type": "final" if is_final else "partial",
                    "text": text,
                    "id": str(uuid.uuid4())
                }))

        finally:
            # Put sentinel event to signal recognition end
            asyncio.run(self.result_queue.put({"type": "done"}))

    async def stream_transcription(self) -> AsyncGenerator[dict, None]:
        # Prepare configs to be used by the API
        config = speech.RecognitionConfig(
            encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
            sample_rate_hertz=16000,
            language_code="en-US",
            enable_automatic_punctuation=True,
        )

        streaming_config = speech.StreamingRecognitionConfig(
            config=config,
            interim_results=True,
        )

        # Spawn worker thread
        loop = asyncio.get_running_loop()
        self.thread_future = loop.run_in_executor(
            None, self._worker_thread, streaming_config
        )

        # Keep yielding results until worker thread ends
        while True:
            event = await self.result_queue.get()
            # Listen for sentinel event to end the stream
            if event.get("type") == "done":
                break
            yield event

        # Ensure thread is fully finished before returning
        if self.thread_future is not None:
            # Prevent blocking event loop (not ideal solution)
            try:
                await asyncio.wait_for(self.thread_future, timeout=1)
            except asyncio.TimeoutError:
                pass  # Thread is sluggish but will exit eventually
