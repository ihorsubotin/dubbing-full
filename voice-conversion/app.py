from chatterbox.vc import ChatterboxVC
import torchaudio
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
	try:
		if obj['pattern'] == 'convert':
			convert(obj['data'])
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

def convert(data):
	#Get input file
	input_file = download_by_filename(data['project'], data['fileName'])
	#Convert
	wav = MODEL.generate(
		audio=input_file,
		target_voice_path=input_file,
	)
	#Saving file
	output_file = os.path.join(FILE_DIR, 'output.wav')
	torchaudio.save(output_file, wav, MODEL.sr)
	#Send file
	post_url = f"{MAIN_SERVICE_URL}/{data['project']}/audio/{data['converted']}"
	files = {'file': open(output_file, 'rb')}
	post_request = requests.post(post_url, files=files)
	post_request.raise_for_status()

MODEL = None

if __name__ == '__main__':
	#Load model
	if torch.cuda.is_available():
		device = "cuda"
	elif torch.backends.mps.is_available():
		device = "mps"
	else:
		device = "cpu"
	MODEL = ChatterboxVC.from_pretrained(device)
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
	channel.queue_declare(queue='coversion', durable=True)
	channel.basic_consume(queue='conversion',
		auto_ack=True,
		on_message_callback=callback)
	print(' [*] Waiting for messages', flush=True)
	channel.start_consuming()