"""Local turn-based test harness. For streaming audio use the LiveKit worker."""
import base64
from fastapi import FastAPI, Request, HTTPException
from app.pipeline import VoicePipeline, DemoProvider, InvalidAudio, StageFailure, MAX_BYTES


def create_app(pipeline: VoicePipeline | None = None) -> FastAPI:
    service = pipeline or VoicePipeline(DemoProvider())
    api = FastAPI(title='Voice Pipeline Lab — offline demo')

    @api.get('/health')
    async def health():
        return {'status': 'ok', 'mode': 'offline_fixture'}

    @api.post('/turn')
    async def turn(request: Request):
        if request.headers.get('content-type', '').split(';')[0].strip().lower() != 'audio/wav':
            raise HTTPException(415, 'Expected audio/wav')
        audio = bytearray()
        async for chunk in request.stream():
            if len(audio) + len(chunk) > MAX_BYTES:
                raise HTTPException(413, 'Audio too large')
            audio.extend(chunk)
        try:
            result = await service.run(bytes(audio))
        except InvalidAudio as exc:
            raise HTTPException(422, str(exc)) from exc
        except StageFailure as exc:
            raise HTTPException(502, {'stage': exc.stage, 'message': 'Voice stage failed'}) from exc
        return {'mode': 'offline_fixture', 'transcript': result.transcript, 'reply': result.reply,
                'audio_wav_base64': base64.b64encode(result.audio).decode('ascii'),
                'input_seconds': result.input_seconds, 'stage_ms': result.stage_ms,
                'total_ms': result.total_ms}

    return api

app = create_app()
