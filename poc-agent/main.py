from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def init_agent():
    return {
        "Hello":"World"
    }