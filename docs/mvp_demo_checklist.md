# MVP Demo Checklist

## Core Flow

- [x] Create session (`POST /api/session/create`)
- [x] Upload CV (`POST /api/cv/upload`)
- [x] Start interview (`POST /api/interview/start`)
- [x] Process next turn (`POST /api/interview/next-turn`)
- [x] End session (`POST /api/session/end`)
- [x] Get report (`GET /api/session/{id}/report`)

## Backend Quality Gates

- [x] DB init on startup
- [x] Standardized error response schema
- [x] Report auto-generation when ending session
- [x] Basic smoke test for E2E API flow
- [ ] Unit tests per use case/repository
- [ ] Real AI providers (non-mock)

## Frontend Quality Gates

- [x] TypeScript compile (`npx tsc --noEmit`)
- [x] Production build (`npm run build`)
- [x] API client wrapper used across setup/interview/report
- [x] ESLint configured non-interactive
- [ ] UX for real STT/TTS recording/playback
- [ ] Better error UX (toast/retry/loading states per request)

## Demo Ops

- [x] `.env.example` for backend
- [x] `.env.example` for frontend
- [x] Windows run scripts (`.ps1`)
- [x] macOS/Linux run scripts (`.sh`)
- [x] Runbook (`README.md`)
