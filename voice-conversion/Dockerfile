FROM python:3.11

WORKDIR /src

RUN apt-get update && apt-get install -y ffmpeg

COPY src/ ./src
COPY pyproject.toml ./
RUN pip install -e .

COPY load.py .
RUN python load.py

COPY app.py .

CMD [ "python", "-u", "./app.py"]