from pyannote.audio import Pipeline
from dotenv import load_dotenv
import os
load_dotenv()
HF_TOKEN = os.getenv('HF_TOKEN')

pipeline = Pipeline.from_pretrained('pyannote/speaker-diarization-community-1', token=HF_TOKEN)