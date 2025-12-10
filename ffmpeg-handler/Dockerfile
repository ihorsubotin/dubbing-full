FROM python:3.13

WORKDIR /src

RUN apt-get update && apt-get install -y ffmpeg

COPY requirements.txt ./

RUN pip install --no-cache-dir -r requirements.txt

COPY app.py ./

CMD [ "python", "-u", "./app.py"]