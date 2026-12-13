"""Run with python -m examples.demo while local server is running."""
from pathlib import Path
import base64
import httpx
from app.pipeline import make_tone

response = httpx.post('http://127.0.0.1:8000/turn', content=make_tone(), headers={'Content-Type':'audio/wav'}, timeout=40)
response.raise_for_status()
data = response.json()
Path('demo-output.wav').write_bytes(base64.b64decode(data.pop('audio_wav_base64')))
print(data)
print('Saved synthetic tone to demo-output.wav (not speech).')
