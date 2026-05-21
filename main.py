import os
from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from agent import run_agent_streaming

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")

app = FastAPI(title="Trip Planner Agent", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def root():
    return FileResponse("static/index.html")


@app.get("/plan")
async def plan_trip(
    destination: str = Query(...),
    budget: float = Query(...),
    currency: str = Query("₹"),
    days: int = Query(..., ge=1, le=14),
    style: str = Query("Comfort"),
):
    if not GROQ_API_KEY:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY not set in .env")
    if not TAVILY_API_KEY:
        raise HTTPException(status_code=500, detail="TAVILY_API_KEY not set in .env")

    async def event_stream():
        try:
            yield "data: __START__\n\n"
            async for token in run_agent_streaming(
                destination=destination,
                budget=budget,
                currency=currency,
                days=days,
                style=style,
                groq_api_key=GROQ_API_KEY,
                tavily_api_key=TAVILY_API_KEY,
            ):
                escaped = token.replace("\n", "\\n")
                yield f"data: {escaped}\n\n"
            yield "data: __DONE__\n\n"
        except Exception as e:
            yield f"data: ❌ Error: {str(e)}\\n\n\n"
            yield "data: __DONE__\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "groq_configured": bool(GROQ_API_KEY),
        "tavily_configured": bool(TAVILY_API_KEY),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)