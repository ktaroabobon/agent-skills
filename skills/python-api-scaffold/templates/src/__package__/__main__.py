"""Start the HTTP server. The port comes from $PORT so that any container platform can set it."""

import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "{{PACKAGE}}.main:app",
        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", "8080")),
        reload=os.environ.get("RELOAD") == "1",
    )


if __name__ == "__main__":
    main()
