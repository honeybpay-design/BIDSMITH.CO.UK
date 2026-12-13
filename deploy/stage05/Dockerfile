FROM acrbidsmith93e18288.azurecr.io/bidsmith-foundation@sha256:1c00089a9089f55a87e0fe1b45a7600b78d8ff1dce6630263344058624f4a289
USER root
RUN apt-get update && apt-get install -y --no-install-recommends fontconfig fonts-liberation && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pypdfium2==5.8.0 Pillow==12.3.0
COPY document_pipeline.py test_document_pipeline.py /app/stage05/
RUN chmod -R a+rX /app/stage05
USER 10001
RUN python /app/stage05/test_document_pipeline.py
CMD ["python","/app/stage05/document_pipeline.py"]
