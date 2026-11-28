from fastapi import FastAPI

app = FastAPI(title="SheCodes EDT")

@app.get("/health")
def health():
    return {"status": "ok"}