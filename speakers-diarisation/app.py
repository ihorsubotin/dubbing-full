from pyannote.audio import Pipeline
import pika
import requests
import os
from dotenv import load_dotenv
import json
from pathlib import Path
import time
import shutil

load_dotenv()
RABBITMQ_URL = os.getenv('RABBITMQ_URL')
MAIN_SERVICE_URL = os.getenv('MAIN_SERVICE_URL')
FILE_DIR = os.getenv('FILE_DIR')
HF_TOKEN = os.getenv('HF_TOKEN')

def callback(ch, method, properties, body):
	#Cleaning temporary directory
	if os.path.isdir(FILE_DIR):
		shutil.rmtree(FILE_DIR)
	os.mkdir(FILE_DIR)
	print(f" [x] Received {body}")
	obj  = json.loads(body)
	try:
		if obj['pattern'] == 'diarisation':
			diarisation(obj['data'])
		else:
			raise 'No pattern was found'
	except Exception as e: 
		print('Error on execution')
		print(e)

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

def diarisation(data):
	#Initialize diarisations
	all_diarisations = []
	#Get all diarisations
	for audio in data['files']:
		input_file = download_by_filename(data['project'], audio['fileName'])
		result = MODEL(input_file)		
		for turn, speaker in result.speaker_diarization:
			all_diarisations.append({
				'forAudio': audio['id'],
				'speaker': speaker,
				'startTime': turn.start,
				'endTime': turn.end,
			})
	#Upload result
	post_url = f"{MAIN_SERVICE_URL}/{data['project']}/diarisation"
	voice_post_request = requests.post(post_url, json=all_diarisations)
	voice_post_request.raise_for_status()

MODEL = None

if __name__ == '__main__':
	#Load model
	MODEL = Pipeline.from_pretrained('pyannote/speaker-diarization-community-1', token=HF_TOKEN)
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
	channel.queue_declare(queue='diarisation', durable=True)
	channel.basic_consume(queue='diarisation',
		auto_ack=True,
		on_message_callback=callback)
	print(' [*] Waiting for messages', flush=True)
	channel.start_consuming()