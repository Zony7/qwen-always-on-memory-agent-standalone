import uvicorn

from memory_agent.config import settings


def main() -> None:
    uvicorn.run(
        "memory_agent.api:app",
        host=settings.host,
        port=settings.port,
        reload=False,
    )


if __name__ == "__main__":
    main()
