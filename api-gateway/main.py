
from fastapi import FastAPI

from registry import router as registry_router
from proxy import router as proxy_router

app = FastAPI(
    title="E-Commerce API Gateway",
    description="LAB 5 - Gateway and Service Discovery",
    version="1.0.0"
)


@app.get("/")
def root():
    return {
        "service": "api-gateway",
        "status": "running",
        "version": "1.0.0"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


# Les routes du registre passent avant le proxy general
app.include_router(registry_router)
app.include_router(proxy_router)
