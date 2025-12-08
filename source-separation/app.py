import demucs.separate
import time
demucs.separate.main(["--two-stems", "vocals", "-n", "htdemucs", "-o", "temp", "temp/meetVoice.wav"])

time.sleep(6000)

print('Hello')