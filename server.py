"""
J.A.R.V.I.S. veb sayti — ishga tushirish.

    python server.py            ->  http://localhost:8000

Sozlamalar: .env.example va QOLLANMA.md (6-bo'lim).
"""
import logging
import os
import sys

import uvicorn

from app.chain import provider_names
from app.config import settings
from app.server import create_app

for _stream in (sys.stdout, sys.stderr):  # Windows konsoli emoji va o'zbekcha harflar uchun
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s")

if __name__ == "__main__":
    cfg = settings()
    app = create_app(cfg)
    # Public rejimda tashqaridan ulanish uchun 0.0.0.0, aks holda faqat shu kompyuter
    host = os.getenv("HOST", "0.0.0.0" if cfg.public else "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    mode = "PUBLIC (internet)" if cfg.public else "lokal"
    print(f"\n🤖 J.A.R.V.I.S. [{mode}, AI: {provider_names()}]: http://localhost:{port}\n")
    uvicorn.run(app, host=host, port=port, proxy_headers=True, forwarded_allow_ips="*")
