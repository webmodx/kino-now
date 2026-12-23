FROM python:3.12-alpine
RUN apk add --no-cache tzdata
COPY server.py /server.py
USER nobody
EXPOSE 8000
CMD ["python3", "-u", "/server.py"]
