# Multi-Agent Business Consultant
#
# Builds an image that can run either interface:
#   Streamlit UI (default):
#     docker run --rm -p 8501:8501 --env-file .env multi-agent-consultant
#   CLI (override the command):
#     docker run --rm --env-file .env multi-agent-consultant \
#       python main.py --data data/sample_sales.csv --demo
#
# Works with zero configuration in demo mode (no ANTHROPIC_API_KEY needed);
# pass --env-file .env (see .env.example) to use real Claude analysis.

FROM python:3.12-slim

WORKDIR /app

# System deps: none beyond what's in python:3.12-slim are required --
# dependencies are pinned in requirements.lock and resolve to compatible wheels
# (pandas, scikit-learn, pypdf, streamlit, plotly, markdown, langgraph,
# anthropic all ship prebuilt wheels for this base image's platform).
COPY requirements.lock .
RUN pip install --no-cache-dir --require-hashes -r requirements.lock

COPY . .

# --browser.gatherUsageStats false matters even outside sandboxed CI:
# Streamlit's telemetry call to data.streamlit.io is non-blocking on a
# normal network, but on any network policy that blocks it outright the
# frontend can stall waiting on it. Disabling it is a no-downside default.
ENV STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    PYTHONUNBUFFERED=1

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')" || exit 1

CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
