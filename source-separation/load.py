import demucs.separate
import os
demucs.separate.main(["--two-stems", "vocals", "-n", "htdemucs_ft", "test.wav"])
os.remove('test.wav')
os.system('rm -rf separated')