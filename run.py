"""로컬 실행: python run.py (PORT 환경변수, 기본 5000)."""

import os

from aeo_clinic.app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "5000")), debug=False)
