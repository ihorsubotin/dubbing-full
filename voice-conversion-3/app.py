import pika
import requests
import os
from dotenv import load_dotenv
import json
import time
import shutil
from pydub import AudioSegment
import math
from elevenlabs.client import ElevenLabs
import os
from io import BytesIO
import traceback

load_dotenv()
RABBITMQ_URL = os.getenv('RABBITMQ_URL')
MAIN_SERVICE_URL = os.getenv('MAIN_SERVICE_URL')
FILE_DIR = os.getenv('FILE_DIR')

elevenlabs = ElevenLabs(
	api_key=os.getenv("ELEVENLABS_API_KEY"),
)

def callback(ch, method, properties, body):
	#Cleaning temporary directory
	if os.path.isdir(FILE_DIR):
		shutil.rmtree(FILE_DIR)
	os.mkdir(FILE_DIR)
	print(f" [x] Received {body}")
	obj  = json.loads(body)
	try:
		if obj['pattern'] == 'convert':
			convert(obj['data'])
		else:
			raise 'No pattern was found'
	except Exception as e: 
		print('Error on execution')
		traceback.print_exc()

def download_by_filename(project, filename):
	get_url = f"{MAIN_SERVICE_URL}/{project}/audio/{filename}"
	input_data = requests.get(get_url).content
	input_file = os.path.join(FILE_DIR, filename)
	with open(input_file, 'wb') as handler:
		handler.write(input_data)
	return input_file

def get_info(project, id):
	get_url = f"{MAIN_SERVICE_URL}/{project}/audio/info/{id}"
	return requests.get(get_url).json()

def convert(data):
	#Create only needed voice
	voice_file = AudioSegment.silent()
	for diarisation in data['diarisations']:
		#Get file info
		reference_id = diarisation['forAudio']
		reference_info = get_info(data['project'], reference_id)
		reference_name = reference_info.get('voiceonly', {}).get('fileName') or reference_info.get('wav', {}).get('fileName')
		#Download file
		reference_file = download_by_filename(data['project'], reference_name)
		reference_audio = AudioSegment.from_wav(reference_file)
		#Add fragment to composition
		startTime = diarisation['startTime']*1000
		endTime = diarisation['endTime']*1000
		crossfade = 0 if endTime - startTime < 200 else 100
		voice_file.append(reference_audio[startTime:endTime], crossfade=crossfade)
	#Save full reference
	if(voice_file.duration_seconds < 10):
		repeat = 20/voice_file.duration_seconds if voice_file.duration_seconds != 0 else 10
		repeat = math.ceil(repeat)
		voice_file = voice_file * repeat
	output_file = os.path.join(FILE_DIR, 'reference.wav')
	voice_file.export(output_file)
	voice = elevenlabs.voices.ivc.create( 
		name="My Voice Clone",
		files=[BytesIO(open(output_file, "rb").read())]			  
	)
	try:
		#Apply for all files
		for audio in data['aduio']:
			#Download original
			dubbed_file = download_by_filename(data['project'], audio['fileName'])
			#Using model
			conversion = elevenlabs.speech_to_speech.convert(
				voice_id=voice.voice_id,
				audio= BytesIO(open(dubbed_file, "rb").read()),
				model_id="eleven_multilingual_sts_v2",
				output_format="mp3_44100_128",
			)
			#Saving result
			converted_file = os.path.join(FILE_DIR, 'output.wav')
			with open(converted_file, "wb") as f:
				for chunk in conversion:
					if chunk: f.write(chunk)
			#Upload to backend
			post_url = f"{MAIN_SERVICE_URL}/{data['project']}/audio/{audio['id']}"
			files = {'file': open(converted_file, 'rb')}
			post_request = requests.post(post_url, files=files)
			post_request.raise_for_status()
	except Exception:
		traceback.print_exc()
	elevenlabs.voices.delete(voice_id=voice.voice_id)

if __name__ == '__main__':
	#Creating RabbitMQ connection
	connection = None
	while True:
		try:
			connection = pika.BlockingConnection(pika.ConnectionParameters(RABBITMQ_URL))
			break
		except pika.exceptions.AMQPConnectionError:
			print("Connection failed, retrying...")
			time.sleep(5)
	#Creating channels
	channel = connection.channel()
	channel.queue_declare(queue='conversion', durable=True)
	channel.basic_consume(queue='conversion',
		auto_ack=True,
		on_message_callback=callback)
	print(' [*] Waiting for messages', flush=True)
	channel.start_consuming()