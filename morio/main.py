import json
import litellm
from fastapi import FastAPI,Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel,Field
from morio.auth import User,identity
from morio.config import setting
app=FastAPI()
class Chat(BaseModel):
 question:str=Field(min_length=1,max_length=4000)
def event(name:str,data:object)->str:
 return f"event: {name}\ndata: {json.dumps(data)}\n\n"
@app.get("/health")
async def health()->dict:
 return {"status":"ok"}
@app.post("/chat")
async def chat(body:Chat,user:User=Depends(identity))->StreamingResponse:
 async def stream():
  try:
   yield event("sources",[])
   response=await litellm.acompletion(model=setting("MODEL","gpt-4o-mini"),api_key=setting("API_KEY"),messages=[{"role":"user","content":body.question}],stream=True)
   async for part in response:
    yield event("token",part.choices[0].delta.content or "")
  except Exception: yield event("error","Unavailable")
  yield event("done",{})
 return StreamingResponse(stream(),media_type="text/event-stream")
