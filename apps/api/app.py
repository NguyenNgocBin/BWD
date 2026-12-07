"""Start the local ASGI server using the API's environment settings."""

import uvicorn
from dotenv import load_dotenv

from museum_api.core.paths import API_ROOT
from museum_api.core.settings import load_settings


if __name__ == "__main__":
    load_dotenv(API_ROOT / ".env")
    runtime_settings = load_settings()
    uvicorn.run(
        "asgi:app",
        host=runtime_settings.host,
        port=runtime_settings.port,
        reload=runtime_settings.debug,
        access_log=False,
    )
