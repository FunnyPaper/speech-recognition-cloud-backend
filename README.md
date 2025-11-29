# Speech Cloud Demo Backend

This project is an example websocket server API written with FastAPI.

## API

The only supported services are azure and google. Azure expects key and region in connection string, 
google requires json with credentials as the first message after connection.

Google
```text
WS /stt/stream/google
```

Azure
```text
WS /stt/stream/azure?key=<KEY>&region=<REGION>
```

## Messages

Clients can expected simple json messages once transcription stream recognizes "something"

* Sent when partial results have been detected
```json
{
  "id": "uuid",
  "type": "partial",
  "text": "string"
}
```

* Sent when final results have been detected - "cohesive" sentence between moments of silence
```json
{
  "id": "uuid",
  "type": "final",
  "text": "string"
}
```

* Sent when error has been caught
```json
{
  "id": "uuid",
  "type": "error",
  "message": "string"
}
```
