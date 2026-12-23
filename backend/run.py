"""Entry point. Usage: python run.py  (config comes from the environment — see .env.example)"""
import os

from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402

app = create_app()

if __name__ == "__main__":
    # Bind to 0.0.0.0 and use PORT env var for Cloud Run compatibility (from Social-Hoppa-2).
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
