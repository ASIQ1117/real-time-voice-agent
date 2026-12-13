# Real-Time Voice Agent Lab

AI-assisted portfolio starter for studying conversational audio systems. It has two independent execution modes:

- **Offline FastAPI lab:** accepts a single PCM WAV turn and runs a provider-neutral STT → reply → TTS pipeline with deterministic fixtures. This mode does **not** recognize speech, generate LLM responses or synthesize spoken words. It returns a synthetic tone and measures only local fixture timings.
- **Optional LiveKit worker:** a separate streaming agent using LiveKit Inference for actual STT, LLM, and TTS. This integration is based on the official SDK quickstart and has been syntax-checked only; it has not been run against a LiveKit project or a microphone.

## Architecture

```mermaid
flowchart LR
    A[Offline WAV input] --> B[Validate size and format]
    B --> C[Fixture STT]
    C --> D[Fixture response]
    D --> E[Fixture tone]
    E --> F[Per-stage timings and audio]
    G[LiveKit room audio] --> H[LiveKit STT]
    H --> I[LLM]
    I --> J[TTS and room audio]
```

The offline service is stateless. It accepts mono 16-bit PCM WAV at 16 or 24 kHz, up to 30 seconds and 2 MB. It bounds individual stage execution time and does not retry ambiguous provider failures. Provider errors are sanitized before returning them to clients.

## Run the offline lab

Python 3.11 is recommended. Create and activate a virtual environment, then:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another terminal with the same environment active, run:

```bash
python -m examples.demo
```

This sends a generated test tone to `POST /turn`, prints the fixture transcript, reply, input duration, and timings, and saves a synthetic output tone to `demo-output.wav`. No microphone, account or API key is needed. The timings are not measurements of real speech models or network latency. `GET /health` identifies the offline mode.

## Optional: real-time LiveKit streaming worker

1. Create a LiveKit Cloud development project and enable the appropriate inference access. Review service pricing, model terms and data-handling settings first.
2. Install the separate optional dependencies: `python -m pip install -r requirements-livekit.txt`.
3. Copy `.env.example` to `.env.local`, set your own LiveKit URL, key and secret locally, and configure supported model identifiers. Never commit credentials.
4. Run `python livekit_worker.py dev`, then use the LiveKit Agent Console for the `voice-lab` agent in your development project. Disclose that the other party is speaking with AI and use nonconfidential test data only.

This worker uses the SDK's streaming session and turn detector. It does not use the offline FastAPI endpoint or its fixture timings. LiveKit Inference may incur charges; no real provider calls were made during development. Model availability, voice settings, and SDK compatibility must be confirmed in the target environment before use.

References: [LiveKit Voice AI quickstart](https://docs.livekit.io/agents/start/voice-ai/) and [pipeline types](https://docs.livekit.io/agents/models/pipelines/).

## Validation

14 local pytest cases passed in the development environment. Coverage includes WAV parsing, truncated and oversized inputs, unsupported sample rate and duration, stage timings, provider errors, timeouts, invalid output, and API validation. The optional worker passed Python syntax compilation only. The Docker image and GitHub Actions workflow are supplied but have not been run. Dependency ranges are not a reproducible lockfile.

## Production roadmap

- Validate real streaming sessions and measure time to first audio, per-provider latency, interruption behavior, and end-to-end response time on a labeled test corpus.
- Add provider integration tests, speech accuracy evaluation, and reliable usage accounting.
- Add session authorization, tenant isolation, rate limits, retention controls, and secure secret handling.
- Benchmark concurrency and establish a cost-per-minute model before introducing telephony or subscriptions.

Do not expose the unauthenticated offline service to public traffic. No proprietary company code or credentials are included. Review and extend the AI-assisted implementation before using it as evidence of your own engineering work.
