"""`python -m sports_api` serves the API. The worker is `python -m sports_api.worker`."""

from sports_api.main import serve

if __name__ == "__main__":
    serve()
