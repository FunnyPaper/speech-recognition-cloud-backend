import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from adapters.azure_adapter import AzureAdapter
from adapters.google_adapter import GoogleAdapter
from adapters.noop_adapter import NoopAdapter

# create and configure client
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.websocket('/stt/stream/{service_type}')
async def stt_stream(
        ws: WebSocket,
        service_type: str,
        key: str | None = None,
        region: str | None = None
):
    await ws.accept()

    # Pick correct adapter based on the path parameter
    # If its invalid then initialize noop adapter
    match service_type:
        case 'azure':
            if key is None or region is None:
                await ws.close(4001, "incorrect-data")
                return

            adapter = AzureAdapter(key, region)
        case 'google':
            if key is not None or region is not None:
                await ws.close(4001, "incorrect-data")
                return

            # We are expecting credentials to be sent as the first message
            credentials = await ws.receive_json()
            adapter = GoogleAdapter(credentials)
        case _:
            adapter = NoopAdapter()

    # Get async generator with transcription results
    result_iter = adapter.stream_transcription()

    # Sender coroutine - retrieve transcription result and send it back to the client
    async def sender():
        try:
            async for event in result_iter:
                await ws.send_json(event)
        except Exception as e:
            await ws.send_json({"type": "error", "message": str(e)})

    # Receiver coroutine - process incoming audio chunks of pcm data
    async def receiver():
        try:
            while True:
                # We are expecting binary audio chunks
                data = await ws.receive_bytes()
                adapter.push_audio(data)
        except (WebSocketDisconnect, RuntimeError):
            # WebsocketDisconnect and RuntimeError (waiting for new chunk when the connection was already closed)
            # are expected so we are silently ending the adapter transcription stream
            adapter.end_stream()
        except Exception as e:
            # Other type of exceptions are not expected so we are also sending the error back to the client
            adapter.end_stream()
            try:
                await ws.send_json({"type": "error", "message": str(e)})
            except:
                pass # Socket is already closed

    # Group send / receive coroutines in event loop so the program will process both of them simultaneously
    await asyncio.gather(sender(), receiver())
