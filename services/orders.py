from fastapi import FastAPI, Request

app = FastAPI()

@app.get("/orders")
def orders():
    return [{"id": 1, "user_id": 1, "amount": 100}]

 