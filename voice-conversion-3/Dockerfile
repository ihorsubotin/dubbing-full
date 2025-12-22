FROM python:3.11

WORKDIR /src

RUN apt-get update && apt-get install -y ffmpeg

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY app.py ./
COPY .env ./

CMD [ "python", "-u", "./app.py"]