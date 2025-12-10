FROM python:3.11

WORKDIR /src

RUN apt-get update && apt-get install -y ffmpeg

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY test.wav .
COPY load.py .
RUN python load.py

COPY app.py ./

CMD [ "python", "-u", "./app.py"]