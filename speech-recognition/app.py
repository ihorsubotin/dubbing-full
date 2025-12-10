import whisper
import time

model = whisper.load_model("turbo")
result = model.transcribe("audio.mp3")
print(result["text"])

time.sleep(6000)

print('Hello')