from elevenlabs.client import ElevenLabs
import os
from io import BytesIO
import traceback

from dotenv import load_dotenv
load_dotenv()

elevenlabs = ElevenLabs(
	api_key=os.getenv("ELEVENLABS_API_KEY"),
)

def start():
	from_voice = 'D:\\Programming\\Unik\\Semester10\\pro\\dubbing-full\\voice-conversion-3/temp/t_combine.mp3'
	voice = elevenlabs.voices.ivc.create( 
		name="My Voice Clone",
		files=[BytesIO(open(from_voice, "rb").read())]			  
	)
	try:
		audio_data = BytesIO(open("D:\\Programming\\Unik\\Semester10\\pro\\dubbing-full\\voice-conversion-3/temp/new voice.wav", "rb").read())
		response = elevenlabs.speech_to_speech.convert(
			voice_id=voice.voice_id,
			audio=audio_data,
			model_id="eleven_multilingual_sts_v2",
			output_format="mp3_44100_128",
		)
		with open(f'D:\\Programming\\Unik\\Semester10\\pro\\dubbing-full\\voice-conversion-3/temp/test.mp3', "wb") as f:
			for chunk in response:
				if chunk:
					f.write(chunk)
	except Exception:
		traceback.print_exc()
	
	elevenlabs.voices.delete(voice_id=voice.voice_id)

	

start()