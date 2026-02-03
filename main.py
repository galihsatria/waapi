import asyncio
from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel
from wa_client import WhatsAppClient
from contextlib import asynccontextmanager
from typing import Optional

# Global client instance
wa_client = WhatsAppClient()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start WhatsApp client on startup
    # We run it in the background so it doesn't block the API startup
    # if login is required.
    asyncio.create_task(wa_client.init())
    yield
    # Clean up on shutdown
    await wa_client.close()

app = FastAPI(
    title="WhatsApp Communication API",
    description="API to automate sending WhatsApp messages using a headless browser.",
    version="1.0.0",
    lifespan=lifespan
)

class MessageRequest(BaseModel):
    phone: str
    message: str

# Add this model after MessageRequest
class ImageMessageRequest(BaseModel):
    phone: str
    image_path: str
    caption: Optional[str] = ""

@app.get("/")
async def root():
    return {
        "status": "online",
        "wa_ready": wa_client.is_ready,
        "message": "WhatsApp API is running. Check /docs for API documentation."
    }

@app.post("/send")
async def send_message(request: MessageRequest):
    if not wa_client.is_ready:
        raise HTTPException(status_code=503, detail="WhatsApp client is not ready (login might be required).")
    
    success = await wa_client.send_message(request.phone, request.message)
    if success:
        return {"status": "success", "message": f"Message sent to {request.phone}"}
    else:
        raise HTTPException(status_code=500, detail="Failed to send message.")

# Add this endpoint after /send
@app.post("/send-image")
async def send_image(request: ImageMessageRequest):
    if not wa_client.is_ready:
        raise HTTPException(status_code=503, detail="WhatsApp client is not ready (login might be required).")
    
    success = await wa_client.send_image(request.phone, request.image_path, request.caption)
    if success:
        return {"status": "success", "message": f"Image sent to {request.phone}"}
    else:
        raise HTTPException(status_code=500, detail="Failed to send image.")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8088)
