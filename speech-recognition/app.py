import whisper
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

def callback(ch, method, properties, body):
	#Cleaning temporary directory
	if os.path.isdir(FILE_DIR):
		shutil.rmtree(FILE_DIR)
	os.mkdir(FILE_DIR)
	print(f" [x] Received {body}")
	obj  = json.loads(body)
	if obj['pattern'] == 'subtitles':
		subtitles(obj['data'])
	else:
		raise 'No pattern was found'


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

def subtitles(data):
	#Initialize subtitles
	all_subtitles = []
	#Get all subtitles
	for audio in data['files']:
		input_file = download_by_filename(data['project'], audio['fileName'])
		result = MODEL.transcribe(input_file)		
		for segment in result['segments']:
			all_subtitles.append({
				'forAudio': audio['id'],
				'text': segment['text'],
				'language': result['language'],
				'startTime': segment['start'],
				'endTime': segment['end'],
			})
	#Upload result
	post_url = f"{MAIN_SERVICE_URL}/{data['project']}/subtitles"
	voice_post_request = requests.post(post_url, json=all_subtitles)
	voice_post_request.raise_for_status()

MODEL = None

if __name__ == '__main__':
	#Load model
	MODEL = whisper.load_model("turbo")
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
	channel.queue_declare(queue='recognition', durable=True)
	channel.basic_consume(queue='recognition',
		auto_ack=True,
		on_message_callback=callback)
	print(' [*] Waiting for messages', flush=True)
	channel.start_consuming()