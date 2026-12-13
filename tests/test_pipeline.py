import asyncio
import base64
import io
import wave
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.pipeline import (VoicePipeline, DemoProvider, InvalidAudio, StageFailure,
                          audio_duration, make_tone, MAX_BYTES)


def run(coro):
    return asyncio.run(coro)


def test_fixture_wav():
    assert audio_duration(make_tone()) == .25


@pytest.mark.parametrize('bad', [b'', b'bad wav', b'x' * (MAX_BYTES + 1), make_tone()[:-5]])
def test_bad_audio(bad):
    with pytest.raises(InvalidAudio):
        audio_duration(bad)


def test_wrong_sample_rate():
    with pytest.raises(InvalidAudio):
        audio_duration(make_tone(rate=8000))


def test_duration_limit():
    with pytest.raises(InvalidAudio):
        audio_duration(make_tone(seconds=31))


def test_stage_metrics():
    result = run(VoicePipeline(DemoProvider()).run(make_tone()))
    assert result.transcript.startswith('Demo transcript')
    assert result.reply.startswith('Demo reply')
    assert audio_duration(result.audio) == .25
    assert set(result.stage_ms) == {'stt','llm','tts'}
    assert all(value >= 0 for value in result.stage_ms.values())


def test_failure_stops_downstream():
    class Broken(DemoProvider):
        async def transcribe(self, audio):
            raise RuntimeError('private credential details')
        async def reply(self, text):
            pytest.fail('LLM should not run')
    with pytest.raises(StageFailure, match='stt failed'):
        run(VoicePipeline(Broken()).run(make_tone()))


def test_timeout():
    class Slow(DemoProvider):
        async def reply(self, text):
            await asyncio.sleep(1)
    with pytest.raises(StageFailure, match='llm failed'):
        run(VoicePipeline(Slow(), timeout_seconds=.01).run(make_tone()))


def test_bad_tts():
    class Bad(DemoProvider):
        async def synthesize(self, text):
            return b'invalid'
    with pytest.raises(StageFailure, match='tts failed'):
        run(VoicePipeline(Bad()).run(make_tone()))


def test_empty_transcript():
    class Empty(DemoProvider):
        async def transcribe(self, audio):
            return '   '
    with pytest.raises(StageFailure, match='stt failed'):
        run(VoicePipeline(Empty()).run(make_tone()))


def test_api_success():
    client = TestClient(create_app())
    assert client.get('/health').json()['mode'] == 'offline_fixture'
    response = client.post('/turn', content=make_tone(), headers={'Content-Type':'audio/wav'})
    assert response.status_code == 200
    assert audio_duration(base64.b64decode(response.json()['audio_wav_base64'])) == .25


def test_api_validation():
    client = TestClient(create_app())
    assert client.post('/turn', content=b'bad').status_code == 415
    assert client.post('/turn', content=b'bad', headers={'Content-Type':'audio/wav'}).status_code == 422
    assert client.post('/turn', content=b'x'*(MAX_BYTES+1), headers={'Content-Type':'audio/wav'}).status_code == 413
