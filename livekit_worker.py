"""Opt-in LiveKit streaming worker using LiveKit Inference.
Requires a configured LiveKit Cloud project. Not exercised by offline CI.
See README for cost, privacy and configuration notes.
"""
import os
from dotenv import load_dotenv
from livekit import agents
from livekit.agents import AgentServer, AgentSession, Agent, inference, TurnHandlingOptions

load_dotenv('.env.local')
server = AgentServer()

@server.rtc_session(agent_name='voice-lab')
async def voice_lab(ctx: agents.JobContext):
    session = AgentSession(
        stt=inference.STT(model=os.getenv('VOICE_STT_MODEL', 'deepgram/nova-3'), language='en'),
        llm=inference.LLM(model=os.getenv('VOICE_LLM_MODEL', 'google/gemma-4-31b-it')),
        tts=inference.TTS(model=os.getenv('VOICE_TTS_MODEL', 'inworld/inworld-tts-2'), voice=os.getenv('VOICE_TTS_VOICE', 'Ashley')),
        turn_handling=TurnHandlingOptions(turn_detection=inference.TurnDetector()),
    )
    await session.start(room=ctx.room, agent=Agent(instructions=(
        'You are an AI voice assistant in a demonstration. Introduce yourself as AI. '
        'Answer briefly, acknowledge uncertainty and do not claim to access customer accounts. '
        'Do not request payment information or sensitive personal data.')))
    await session.generate_reply(instructions='Introduce yourself as an AI demo and offer help.')

if __name__ == '__main__':
    agents.cli.run_app(server)
