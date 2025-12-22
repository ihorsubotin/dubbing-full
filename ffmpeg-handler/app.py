import pika
import requests
import os
from dotenv import load_dotenv
import json
from pydub import AudioSegment
import time
import shutil
import traceback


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
	#Handle request
	obj  = json.loads(body)
	try:
		if obj['pattern'] == 'convert':
			convert(obj['data'])
		elif obj['pattern'] == 'render':
			render(obj['data'])
		else:
			raise 'No pattern was found'
	except Exception: 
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
	#Get input file
	input_file = download_by_filename(data['project'], data['fileName'])
	#Convert info output file
	output_file = os.path.join(FILE_DIR, 'output.wav')
	try:
		os.system(f"ffmpeg -y -i {input_file} {output_file}")
	except:
		print('Unable to convert file')
		output_file = ''
	audio = AudioSegment.from_wav(output_file)
	params = {
		'samplingRate': audio.frame_rate,
		'duration': len(audio)*1.0/1000
	}
	#Upload result
	post_url = f"{MAIN_SERVICE_URL}/{data["project"]}/audio/{data['id']}"
	files = {'file': open(output_file, 'rb')}
	post_request = requests.post(post_url, files=files, data=params)
	post_request.raise_for_status()

def render(data):
	#Loading start file
	to_aduio = data['mappings'][0]['toAudio']
	to_info = get_info(data['project'], to_aduio)
	to_filename = to_info.get('backgroundonly', {}).get('fileName') or to_info.get('wav', {}).get('fileName')
	to_file = download_by_filename(data['project'], to_filename)
	audio = AudioSegment.from_wav(to_file)
	#Appling mappings
	for mapping in data['mappings']:
		from_info = get_info(data['project'], mapping['fromAudio'])
		from_filename = from_info.get('converted', {}).get('fileName') or from_info.get('wav', {}).get('fileName')
		from_file = download_by_filename(data['project'], from_filename)
		overlay = AudioSegment.from_wav(from_file)
		overlay = overlay[mapping['fromStartTime']*1000: mapping['fromEndTime']*1000]
		audio = audio.overlay(overlay, position=mapping['toStartTime']*1000)
	#Exporting
	output_file = os.path.join(FILE_DIR, 'output.wav')
	audio.export(output_file, format='wav')
	format = data['format']
	if format == 'original':
		format = to_info['raw']['fileName'].split('.')[-1]
	print(format)
	send_file = output_file
	if format == 'mp4':
		original = download_by_filename(data['project'], to_info['raw']['fileName'])
		send_file = os.path.join(FILE_DIR, 'output.' + format)
		os.system(f"ffmpeg -y -i {original} -i {output_file} -map 1:a -map 0:v -c:v copy {send_file}")
	elif format != 'wav':
		send_file = os.path.join(FILE_DIR, 'output.' + format)
		os.system(f"ffmpeg -y -i {output_file} {send_file}") 
	#Posting results
	params = {
		'samplingRate': audio.frame_rate,
		'duration': len(audio)*1.0/1000
	}
	post_url = f"{MAIN_SERVICE_URL}/{data["project"]}/audio/{data['outputId']}"
	files = {'file': open(send_file, 'rb')}
	post_request = requests.post(post_url, files=files, data=params)
	post_request.raise_for_status()


if __name__ == '__main__':
	#Creating RabbitMQ connection
	connection = None
	while True:
		try:
			connection = pika.BlockingConnection(pika.ConnectionParameters(RABBITMQ_URL))
			break
		except:
			print("Connection failed, retrying...")
			time.sleep(5)
	channel = connection.channel()
	channel.queue_declare(queue='media', durable=True)
	channel.basic_consume(queue='media',
		auto_ack=True,
		on_message_callback=callback)
	print(' [*] Waiting for messages')
	channel.start_consuming()

