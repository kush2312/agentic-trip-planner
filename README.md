# ✈️ AI Trip Planner — Setup & Run Guide

A streaming agentic travel planner powered by **Gemini 1.5 Flash** + **LangChain** + **DuckDuckGo Search**, served via **FastAPI** with a clean HTML/Tailwind frontend.

---

## 🚀 Quick Start (5 minutes)

### 1. Clone / unzip the project

```bash
cd trip-planner
```

### 2. Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate        # Mac/Linux
# venv\Scripts\activate         # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Get a free Gemini API key

1. Go to [https://aistudio.google.com/](https://aistudio.google.com/)
2. Sign in with Google → **Get API key** → **Create API key**
3. Copy the key (starts with `AIza...`)

You can either:
- Enter it directly in the web form each time (easiest), or
- Create a `.env` file: `cp .env.example .env` and paste your key there

### 5. Start the server

```bash
python main.py
```

You'll see:
```
INFO:     Uvicorn running on http://0.0.0.0:8000
```

### 6. Open the app

Visit **[http://localhost:8000](http://localhost:8000)** in your browser.

---

## 🎯 How to Use

1. **Fill the form:**
   - Destination (e.g. "Bali, Indonesia" or "Paris, France")
   - Budget + currency (₹ / $ / € / £)
   - Number of days (1–14)
   - Travel style: Budget 🎒 / Comfort 🏨 / Luxury ✨

2. **Paste your Gemini API key** in the API key field

3. **Click "Generate Itinerary"** — watch the agent think live:
   - It searches DuckDuckGo up to 6 times
   - Builds a day-by-day plan with morning/afternoon/evening slots
   - Shows per-day cost tables + total budget breakdown
   - Adds 3 practical travel tips

---

## 📁 Project Structure

```
trip-planner/
├── main.py          # FastAPI app + /plan SSE streaming endpoint
├── agent.py         # LangChain ReAct agent + DuckDuckGo tool + streaming
├── prompts.py       # System prompt + output format template
├── static/
│   └── index.html   # Form UI + live streaming display (Tailwind CSS)
├── requirements.txt
├── .env.example
└── README.md
```

---

## ⚙️ How It Works

```
User fills form → GET /plan?... → FastAPI
  → Spawns LangChain ReAct agent in thread pool
  → Agent calls Gemini 1.5 Flash (streaming)
  → Agent uses DuckDuckGo tool (max 6 calls)
  → Tokens streamed via Server-Sent Events (SSE)
  → Frontend renders markdown live as tokens arrive
```

### Agent flow (ReAct loop):
```
Thought → Action (web_search) → Observation → ... → Final Answer
```

The agent decides what to search for based on the destination and travel style, then synthesizes everything into the structured itinerary format.

---

## 🔧 Customization

| File | What to change |
|------|---------------|
| `prompts.py` | `SYSTEM_PROMPT` — modify output format, add/remove sections |
| `agent.py` | `LimitedDuckDuckGoSearch(max_calls=6)` — increase search limit |
| `agent.py` | `temperature=0.7` — lower for more factual, higher for creative |
| `static/index.html` | UI colors, fonts, layout |

---

## 🐛 Troubleshooting

| Problem | Fix |
|---------|-----|
| `ModuleNotFoundError` | Run `pip install -r requirements.txt` in your venv |
| `GOOGLE_API_KEY` error | Enter key in the form field or add to `.env` |
| "Search limit reached" | Normal — agent uses cached info after 6 searches |
| Blank itinerary | Check terminal for LangChain parsing errors; retry |
| Port 8000 in use | `uvicorn main:app --port 8001` |

---

## 📝 Notes

- **No flight APIs** — transport costs are estimates based on search results
- **Single destination only** — multi-city is out of scope
- **Runs locally** — no deployment config included
- **Free tier friendly** — Gemini Flash + DuckDuckGo = $0 cost
