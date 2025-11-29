import asyncio
import uuid

from adapters.base_adapter import BaseSTTAdapter
from azure.cognitiveservices.speech import SpeechConfig, AudioConfig, SpeechRecognizer, ResultReason
from azure.cognitiveservices.speech.audio import PushAudioInputStream


class AzureAdapter(BaseSTTAdapter):
    def __init__(self, subscription_key=None, region=None):
        """Adapter utilizing azure speech recognition API."""

        # Store api auth data
        self.key = subscription_key
        self.region = region

        # Prepare continuous stream for audio chunks and queue for trnscription result
        self.audio_stream = PushAudioInputStream()
        self.queue = asyncio.Queue()

        # Initialize main class of the api - SpeechRecognizer
        speech_config = SpeechConfig(subscription=self.key, region=self.region)
        audio_config = AudioConfig(stream=self.audio_stream)
        self.recognizer = SpeechRecognizer(speech_config, audio_config)

        # Get event loop reference for thread-safe scheduling
        self.loop = asyncio.get_running_loop()

        # Register callbacks for the recognizer
        self.recognizer.recognizing.connect(self._on_partial)
        self.recognizer.recognized.connect(self._on_final)
        self.recognizer.canceled.connect(self._on_error)

        # Finally start the recognition process asynchronously to prevent server freezing
        self.recognizer.start_continuous_recognition_async()


    def _on_partial(self, evt):
        self.loop.call_soon_threadsafe(
            self.queue.put_nowait,
            {"type": "partial", "id": str(uuid.uuid4()), "text": evt.result.text}
        )

    def _on_final(self, evt):
        try:
            # Proceed only if the current audio chunks were resolved to be a speech
            if evt.result.reason == ResultReason.RecognizedSpeech:
                self.loop.call_soon_threadsafe(
                    self.queue.put_nowait,
                    {"type": "final", "id": str(uuid.uuid4()), "text": evt.result.text}
                )
        except Exception as e:
            self.loop.call_soon_threadsafe(
                self.queue.put_nowait,
                {"type": "error", "message": str(e)}
            )

    def _on_error(self, evt):
        # If there's no error details we are just assigning the "canceled" as the reason
        message = getattr(evt, 'error_details', 'canceled')
        self.loop.call_soon_threadsafe(
            self.queue.put_nowait,
            {"type": "error", "message": message}
        )

    async def stream_transcription(self):
        while True:
            item = await self.queue.get()
            # Check if sentinel value were set and finish iterator if so
            if item == "__END__":
                break
            yield item

    def push_audio(self, chunk: bytes):
        self.audio_stream.write(chunk)

    def end_stream(self):
        self.audio_stream.close()
        self.recognizer.stop_continuous_recognition_async()

        # Signal end of the stream by putting some sentinel value
        self.loop.call_soon_threadsafe(
            self.queue.put_nowait,
            "__END__"
        )
