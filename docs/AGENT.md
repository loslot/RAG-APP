# AGENT.md — LosRAG model & machine notes

Read this before working on models or performance, so the analysis below does not have to be redone.
Last checked: 2026-12-15.

## 1. Models this project uses

| Role | Model | Parameters | Size on disk | Where it is set |
|---|---|---|---|---|
| Chat LLM (default in code) | `qwen3:4b-instruct-2507-q4_K_M` | ~4.0 B | 2.5 GB (4-bit) | `backend/app/config.py` (`ollama_model`) |
| Chat LLM (your `.env`) | `gemma3:4b` | ~4.3 B (incl. vision encoder) | 3.4 GB (4-bit) | `backend/.env` (`OLLAMA_MODEL`) |
| Embeddings | `bge-m3` | ~568 M | 1.2 GB (FP16) | `EMBED_MODEL` |
| Speech-to-text (only when you **upload audio/video**: mp3, wav, m4a, ogg, flac, mp4, mkv, mov, webm) | Whisper `small` via faster-whisper | ~244 M | ~0.5 GB | `WHISPER_MODEL` |
| Cloud option | `claude-haiku-5-5` | not published | — | `LLM_PROVIDER=claude` |

The order that decides which value is used: `data/model_settings.json` (web UI) > `.env` > defaults in `config.py`.

### ✅ Fixed (2026-12-15): bad overrides in `backend/data/model_settings.json`
It currently contains placeholder values, probably from testing the API in Swagger `/docs`:
```json
{"ollama_model": "string", "claude_model": "string", "llm_max_tokens": 64,
 "llm_temperature": 1.0, "context_token_budget": 300, "top_k": 1, "llm_provider": "ollama"}
```
These win over `.env`, so the app asks Ollama for a model called `string` (not found). Answers are also cut off at 64 tokens and use only 1 chunk.
Symptom: `⚠ Model 'string' is not downloaded. Run: ollama pull string`.
**Fixed** with `curl -X DELETE localhost:8020/settings/model` (same as Settings → Reset). Now back to `.env` values (`gemma3:4b`, 1024 tokens, top_k 5).
If it happens again: don't use Swagger's default `"string"` values on `PUT /settings/model`.
Note: the backend runs on port **8020** (see `frontend/.env.local`). Port 8000 is something else.

## 2. This machine (measured)

| Part | Value |
|---|---|
| CPU | Intel i7-8750H, 6 cores / 12 threads, up to 4.1 GHz, AVX2 (no AVX-512) |
| RAM | 15 GiB, of which ~7.4 GiB was free while idle (8 GiB in use) + 4 GiB swap |
| GPU | NVIDIA GTX 1060 Mobile (Pascal GP106, usually 6 GB VRAM) + Intel UHD 630 |
| GPU driver | **Not working.** `nvidia-open-dkms 620.85` is installed but the module does not load. `nvidia-smi` fails. |
| Ollama | `ollama 0.40.21` (Arch CPU-only package), so `ollama ps` shows **100% CPU** |
| Disk | 93 GB free |

Benchmark of `qwen3:4b-instruct-2507-q4_K_M` (`ollama run --verbose`, short prompt):

| Step | Result |
|---|---|
| Model load (cold) | 8.1 s |
| Prompt reading | ~24 tok/s here, ~60 tok/s on longer prompts (number in `config.py`) |
| Writing the answer | **9.0 tok/s** |
| RAM used | 3.2 GB |

In practice, a RAG question with ~1500 tokens of context takes ~25 s before the first word, then ~9 words/s.

## 3. Why not an 8B model (for now)

On a CPU, speed depends on memory bandwidth: every generated token reads the whole model once.
The test above shows ~22 GB/s in practice (2.5 GB × 9 tok/s).

| | 4B q4_K_M (now) | 8B q4_K_M |
|---|---|---|
| Weights | 2.5 GB | ~5.2 GB |
| KV cache at `num_ctx=8192` | ~0.6 GB | ~1.2 GB |
| Writing speed | ~9 tok/s | **~4 tok/s** |
| Reading a 1500-token prompt | ~25 s | **~50–60 s** |
| 1024-token answer | ~2 min | **~4+ min**, close to the 300 s `LLM_TIMEOUT_S` |

RAM is the other limit: 8B (~6.4 GB) + bge-m3 (1.2 GB) + Whisper (loaded on the first audio/video upload, then kept in RAM) + browser/Next.js does not fit in ~7.4 GB free RAM, so it would swap and get even slower.
**In short: the main problem is not the model. The GPU is unused, so everything runs on the CPU.**

## 4. What to improve

### Machine (most important first)
1. **Get the GPU working. This is the biggest win, and it costs nothing.**
   - The GTX 1060 is Pascal. `nvidia-open` supports only Turing (GTX 16xx/RTX 20xx) and newer, and the 590+ driver series no longer supports Pascal. Use the legacy branch:
     `sudo pacman -Rns nvidia-open-dkms nvidia-utils` → install `nvidia-580xx-dkms nvidia-580xx-utils` (AUR) → reboot → check `nvidia-smi`.
   - Ollama needs a GPU build. The Arch `ollama` package is CPU-only. Note that CUDA 13 also dropped Pascal, so try in this order:
     a. `ollama-vulkan` (Arch), or b. the official Ollama binary (it includes CUDA 12 runners that support compute 6.1).
     Then check `ollama ps`. It should show `100% GPU`.
   - Expected with a 4B model fully on the GPU: ~35–50 tok/s writing, and reading a prompt in 1–2 s instead of ~25 s.
   - Whisper (`WHISPER_DEVICE=auto`) will also use CUDA once the driver works, so audio/video uploads get transcribed much faster.
   - For better Khmer transcription, try `WHISPER_MODEL=medium` or `large-v3` (~1.5 B params, needs the GPU to be usable).
2. **RAM 16 → 32 GB** (2× DDR4-2666 SO-DIMM, the laptop supports up to 64 GB). This lets an 8B model plus embeddings run without swapping.
3. Keep the laptop plugged in, use the `performance` power profile, and make sure the cooling works. The 8750H slows down a lot when it gets hot.
4. Long term: a GPU with 12–16 GB of VRAM (or a desktop) for 8B–14B models at full speed.

### Model / config
1. ~~Fix `data/model_settings.json`~~ ✅ done.
2. Lower `OLLAMA_NUM_CTX` 8192 → **4096**. The real prompt is ~1500 context + 500 history + system prompt + 1024 answer ≈ 3.5k tokens, and a smaller context saves RAM/VRAM.
3. CPU only (now): stay on a **4B** model. Compare `qwen3:4b-instruct-2507` and `gemma3:4b` on your own Khmer questions and keep the better one. Set only one of them in `.env`; the `OLLAMA_THINK=false` line is needed only for gemma3.
4. After the GPU works (6 GB VRAM):
   - 4B fully on the GPU → fast. This is the recommended default.
   - `qwen3:8b` q4_K_M (~5.2 GB) with `num_ctx 4096` just about fits, or runs a few layers on the CPU. Expect ~15–25 tok/s. It is worth trying for better Khmer answers.
   - Keep `bge-m3` for embeddings (good multilingual/Khmer support). It is small enough to share the GPU or stay on the CPU.
5. For the best answer quality, use `LLM_PROVIDER=claude` (cloud, paid). The API key goes only in `.env`, never committed.

## 5. Quick commands
```bash
ollama ps                                   # CPU or GPU? how much memory?
echo "hi" | ollama run <model> --verbose    # speed check (eval rate = tok/s)
nvidia-smi                                  # GPU driver alive?
free -h                                     # free RAM
```
