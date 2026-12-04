from fastapi import FastAPI

app = FastAPI(title="SheCodes API")


@app.get("/health")
def health():
    return {"status": "ok"}


