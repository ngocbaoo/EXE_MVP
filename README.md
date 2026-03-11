# AI Interview MVP

Ung dung phong van mo phong cho ung vien Viet Nam.

- Backend: FastAPI + SQLAlchemy + SQLite
- Frontend: Next.js 14 + TypeScript
- Realtime worker (optional): FastAPI service rieng cho LiveKit turn-taking

## Doi tuong muc tieu

- Level: `intern`, `fresher`, `junior`
- Nganh/vai tro: `AI`, `Data`, `Frontend`, `Backend`, `SWE`, `BA`, `Marketing`, `HR`
- Ngon ngu mac dinh: tieng Viet (co the chen thuat ngu tieng Anh theo ngu canh)

## 1. Yeu cau moi truong

- Python 3.10+
- Node.js 18+

## 2. Cai dat

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### Cau hinh CV + LLM (Gemini)

- Dat `CV_PROVIDER=gemini` neu muon bat buoc dung LLM, hoac de `CV_PROVIDER=hybrid` de co fallback rule-based.
- Dat `LLM_PROVIDER=gemini` cho interviewer/evaluator.
- Dat `GEMINI_API_KEYS=<key1>,<key2>,<key3>,...`
- Dat `GEMINI_MODELS=gemini-2.5-flash,gemini-2.5-flash-lite`
- Tuy chon:
  - `GEMINI_INTERVIEW_MODELS=gemini-2.5-flash,gemini-2.5-flash-lite`
  - `GEMINI_EVALUATOR_MODELS=gemini-2.5-flash,gemini-2.5-flash-lite`
  - `GEMINI_API_KEY`, `GEMINI_MODEL` (tuong thich nguoc)

Co che failover cho CV extractor:
- Het quota/rate/token o model hien tai -> tu dong chuyen sang model tiep theo tren cung API key.
- Het toan bo model tren API key hien tai -> tu dong chuyen sang API key tiep theo.

### Frontend

```bash
cd frontend
npm install
cp .env.example .env.local
```

### Agent Worker (cho LiveKit full turn-taking)

```bash
cd agent-worker
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## 3. Chay demo

### Windows (PowerShell)

```powershell
.\scripts\run_demo.ps1
```

Bat them realtime worker:

```powershell
.\scripts\run_demo.ps1 -RunWorker
```

Neu port `8787` dang duoc su dung:

```powershell
.\scripts\run_demo.ps1 -BackendPort 8010
```

Ghi chu:
- Du an dung `127.0.0.1` thay vi `localhost` de tranh xung dot proxy local tren mot so may Windows.
- Port backend mac dinh: `8787`.

Chay rieng tung service:

```powershell
.\scripts\run_backend.ps1
.\scripts\run_frontend.ps1
.\scripts\run_agent_worker.ps1
```

### macOS/Linux

```bash
./scripts/run_backend.sh
./scripts/run_frontend.sh
./scripts/run_agent_worker.sh
```

## 4. Kiem tra nhanh

Frontend:

```bash
cd frontend
npm run lint
npm run build
```

Backend smoke flow:
- `GET /health`
- `POST /api/session/create`
- `POST /api/cv/upload`
- `POST /api/interview/start`
- `POST /api/interview/next-turn`
- `POST /api/session/end`
- `GET /api/session/{id}/report`

## 5. Ghi chu

- CV extractor ho tro `mock`, `hybrid` va `gemini`.
- STT ho tro `mock` va `openai` (`gpt-4o-mini-transcribe`) qua `STT_PROVIDER`.
- Interviewer/Evaluator LLM ho tro `mock` va `gemini` qua `LLM_PROVIDER`.
- TTS ho tro `mock` va `openai` (`gpt-4o-mini-tts`) qua `TTS_PROVIDER`.
- Realtime APIs:
  - `POST /api/realtime/session/start`
  - `POST /api/realtime/session/stop`
  - `GET /api/realtime/session/{id}/state`
- Neu bat LiveKit full mode tren FE (`NEXT_PUBLIC_INTERVIEW_TRANSPORT=livekit_full`), backend nen cau hinh:
  - `AGENT_RUNTIME_PROVIDER=http`
  - `AGENT_WORKER_URL=http://127.0.0.1:8790`
  - `AGENT_INTERNAL_TOKEN=<shared-secret>`
- API contract: `docs/api_contract.md`.
