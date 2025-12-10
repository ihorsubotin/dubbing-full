import pika
import requests
import os
from dotenv import load_dotenv
import json
from pathlib import Path
import demucs.separate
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
	try:
		if obj['pattern'] == 'separate':
			separate(obj['data'])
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

def separate(data):
	#Get input file
	input_file = download_by_filename(data['project'], data['fileName'])
	#Convert
	demucs.separate.main(["--two-stems", "vocals", "-n", "htdemucs", "-o", "temp", input_file])
	#Upload voice
	name = Path(input_file).stem
	voiceonly = os.path.join(FILE_DIR, 'htdemucs', name, 'vocals.wav')
	voice_post_url = f"{MAIN_SERVICE_URL}/{data['project']}/audio/{data['toVoiceonly']}"
	voice_files = {'file': open(voiceonly, 'rb')}
	voice_post_request = requests.post(voice_post_url, files=voice_files)
	voice_post_request.raise_for_status()
	print('Voice uploaded')
	#Upload background
	backgroundonly = os.path.join(FILE_DIR, 'htdemucs', name, 'no_vocals.wav')
	background_post_url = f"{MAIN_SERVICE_URL}/{data['project']}/audio/{data['toBackgroundonly']}"
	background_files = {'file': open(backgroundonly, 'rb')}
	background_post_request = requests.post(background_post_url, files=background_files)
	background_post_request.raise_for_status()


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
	channel.queue_declare(queue='separation', durable=True)
	channel.basic_consume(queue='separation',
		auto_ack=True,
		on_message_callback=callback)
	print(' [*] Waiting for messages', flush=True)
	channel.start_consuming()