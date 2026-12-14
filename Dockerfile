FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    SISHI_FONT_PATH=/usr/share/fonts/sishi/NotoSansSC-VF.ttf

WORKDIR /srv

COPY requirements-app.txt .
RUN pip install -r requirements-app.txt

# ADD --chmod also applies to parent dirs it creates; pre-create so they stay 755
RUN useradd --create-home --uid 10001 sishi && mkdir -p /usr/share/fonts/sishi
ADD --checksum=sha256:a3041811a78c361b1de50f953c805e0244951c21c5bd412f7232ef0d899af0da \
    --chmod=644 \
    https://raw.githubusercontent.com/google/fonts/2894aab31764f10f29c421bdfd2340d3b382d384/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf \
    /usr/share/fonts/sishi/NotoSansSC-VF.ttf

COPY app/ app/
USER sishi

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
