# 🤖 LLM Agents Lab

Hands-on work from **Block 4 (AI Agents & LLMs)** of my Master's in Big Data & Artificial Intelligence at the
Cámara de Comercio de Madrid.

The scenario is a fictional coffee roaster (**Tostadero Retiro**) with a SQLite database of clients, orders and
machines. On top of it I built and evaluated the whole stack, step by step: calling three LLM providers,
structured outputs, tool calling, agents (first from scratch, then with LangChain) and conversation memory.

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI_SDK-412991?logo=openai&logoColor=white)
![Anthropic](https://img.shields.io/badge/Anthropic_SDK-191919?logo=anthropic&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain_+_LangGraph-1C3C3C?logo=langchain&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

---

## 📊 Highlights

**1. Same task, three providers** ([full report](reports/01-provider-comparison.md))

I sent 5 real-style customer emails to three models via OpenRouter and measured latency, tokens, cost and quality.

| Model | Avg. latency | Avg. output tokens | Avg. cost / email | Quality (1-5) |
| --- | --- | --- | --- | --- |
| openai/gpt-5.4-mini | **1.31 s** | **54** | **$0.000284** | **4.0** |
| anthropic/claude-haiku-4.5 | 1.94 s | 71 | $0.000422 | 3.2 |
| google/gemini-3.8-flash | 4.54 s | 455 | $0.001739 | 3.6 |

Gemini spends ~8x more output tokens because it is a reasoning model: the hidden chain of thought is billed as
output. With `max_tokens=20` it even returned an empty answer.

**2. Structured outputs and tool calling** ([full report](reports/02-structured-output-and-tools.md))

- Email classifier with Pydantic schemas and an **18-case evaluation set** (irony, English, mixed intents...):
  all three providers reach **18/18** after reviewing one ambiguous label.
- Tool loop with OpenAI (Responses API) and Claude (Messages API) over the real database, including dangerous
  requests ("delete order 1003") that the assistant must refuse.

**3. Agents: from scratch vs LangChain** ([full report](reports/03-agents-scratch-vs-langchain.md))

- A tool-using support agent written **from scratch** (loop, tools, step limit, human approval) and the same
  agent with **LangChain** (`HumanInTheLoopMiddleware`, `ModelCallLimitMiddleware`).
- Ablation experiments: removing prompt rules, lowering `max_steps`, rejecting approvals. Main findings: nobody
  validated the machine SKU, so the agent invented one; and after a rejection both agents told the customer
  something that was not true.

**4. Memory and context** ([full report](reports/04-memory-and-context.md))

- Conversation **compaction** from scratch, with input tokens per turn before and after summarising.
- **Persistent threads and per-client memory** with LangGraph (`SqliteSaver` + `SqliteStore`), plus a
  "forget me" tool that deletes the client's preferences and threads, and a privacy table of what is stored,
  where and for how long.

> The reports are written in Spanish. Full traces of every run are in [`traces/`](traces/).

---

## 🗂️ Structure

| File | What it does |
| --- | --- |
| `crear_bd.py` | Creates the demo SQLite database (`tostadero.db`) |
| `llm_client.py` | A common interface (`LLM`) over OpenAI, Anthropic and Gemini |
| `s1_hola_tres.py` · `s1_comparativa.py` · `s1_streaming.py` | Provider comparison, metrics to CSV, streaming |
| `s2_extraer_correo.py` | Structured output with Pydantic + evaluation set |
| `herramientas.py` | Tools as Python functions + their JSON schemas for OpenAI and Claude |
| `s2_chat_herramientas.py` · `s2_chat_claude.py` | Tool-calling loop with OpenAI and with Claude |
| `s3_agente.py` · `s3_experimentos.py` | Agent from scratch and its experiments |
| `s3_agente_langchain.py` | Same agent with LangChain |
| `s4_compactar.py` · `s4_compactar_prueba.py` | Context compaction from scratch |
| `s4_memoria_langchain.py` · `s4_ver_bd.py` | Persistent threads and long-term memory with LangGraph |

---

## ▶️ Run it

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        # then paste your OpenRouter key in .env
python crear_bd.py
python s1_hola_tres.py
```

All models are reached through [OpenRouter](https://openrouter.ai/), so a single API key is enough.

---

*The exercise statements and starter code come from the course; the implementations, experiments and
analyses are my own work.*
