FROM python:3.11-slim
WORKDIR /work
ENV PYTHONPATH=/work/src PYTHONDONTWRITEBYTECODE=1 SHADOW_STORE=/press/desk.sqlite
COPY src /work/src
COPY sample_data /work/sample_data
RUN mkdir /press
EXPOSE 8080
CMD ["python3", "-m", "shadowbench", "serve", "--host", "0.0.0.0"]
