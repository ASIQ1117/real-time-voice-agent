"""Provider-neutral, single-turn voice pipeline for offline development."""
import asyncio
import io
import math
import struct
import time
import wave
from dataclasses import dataclass
from typing import Protocol, Awaitable, TypeVar

MAX_BYTES = 2_000_000
MAX_SECONDS = 30
T = TypeVar('T')

class InvalidAudio(ValueError):
    pass

class StageFailure(RuntimeError):
    def __init__(self, stage: str):
        self.stage = stage
        super().__init__(f'{stage} failed')


def audio_duration(audio: bytes) -> float:
    if not audio or len(audio) > MAX_BYTES:
        raise InvalidAudio('Audio must be 1–2,000,000 bytes')
    try:
        with wave.open(io.BytesIO(audio), 'rb') as w:
            if w.getnchannels() != 1 or w.getsampwidth() != 2 or w.getframerate() not in (16000, 24000):
                raise InvalidAudio('Use mono 16-bit PCM WAV at 16 or 24 kHz')
            frames = w.getnframes()
            duration = frames / w.getframerate()
            if not 0 < duration <= MAX_SECONDS:
                raise InvalidAudio('Audio duration must be greater than zero and at most 30 seconds')
            if len(w.readframes(frames)) != frames * 2:
                raise InvalidAudio('Truncated WAV data')
            return duration
    except (wave.Error, EOFError, struct.error) as e:
        raise InvalidAudio('Invalid PCM WAV') from e


def make_tone(seconds: float = 0.25, rate: int = 16000) -> bytes:
    """Synthetic, low-volume test tone; this is NOT speech."""
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        samples = (int(1200 * math.sin(2 * math.pi * 440 * i / rate)) for i in range(int(seconds * rate)))
        w.writeframes(b''.join(struct.pack('<h', x) for x in samples))
    return buf.getvalue()


class VoiceProvider(Protocol):
    async def transcribe(self, audio: bytes) -> str: ...
    async def reply(self, transcript: str) -> str: ...
    async def synthesize(self, text: str) -> bytes: ...


class DemoProvider:
    """Deterministic fixtures. Does not recognize speech or synthesize words."""
    async def transcribe(self, audio: bytes) -> str:
        return 'Demo transcript: how can I track my order?'

    async def reply(self, transcript: str) -> str:
        return 'Demo reply: I can help explain order tracking.'

    async def synthesize(self, text: str) -> bytes:
        return make_tone()


@dataclass(frozen=True)
class Turn:
    transcript: str
    reply: str
    audio: bytes
    input_seconds: float
    stage_ms: dict[str, float]
    total_ms: float


class VoicePipeline:
    def __init__(self, provider: VoiceProvider, timeout_seconds: float = 10):
        if timeout_seconds <= 0:
            raise ValueError('Positive timeout required')
        self.provider = provider
        self.timeout_seconds = timeout_seconds

    async def run(self, audio: bytes) -> Turn:
        duration = audio_duration(audio)
        started = time.perf_counter()
        metrics = {}

        async def stage(name: str, operation: Awaitable[T]) -> T:
            before = time.perf_counter()
            try:
                return await asyncio.wait_for(operation, timeout=self.timeout_seconds)
            except Exception as exc:
                # Never include provider exception details or audio in public errors.
                raise StageFailure(name) from exc
            finally:
                metrics[name] = round((time.perf_counter() - before) * 1000, 3)

        transcript = await stage('stt', self.provider.transcribe(audio))
        if not isinstance(transcript, str) or not transcript.strip() or len(transcript) > 4000:
            raise StageFailure('stt')
        reply = await stage('llm', self.provider.reply(transcript))
        if not isinstance(reply, str) or not reply.strip() or len(reply) > 4000:
            raise StageFailure('llm')
        output = await stage('tts', self.provider.synthesize(reply))
        try:
            audio_duration(output)
        except InvalidAudio as exc:
            raise StageFailure('tts') from exc
        return Turn(transcript, reply, output, duration, metrics, round((time.perf_counter() - started) * 1000, 3))
