# AI Interview MVP Architecture

## Philosophy
The backend follows Domain-Driven Design (DDD) principles combined with Hexagonal Architecture (Ports & Adapters).
We isolate pure business logic in the `domain` layer and communicate with the outside world (DB, AI Models, APIs) using interfaces defined in the `ports` layer. The specific technology choices (SQLite, Mock LLM vs OpenAI) reside in the `adapters` layer.

## Layers
1. **Domain (`domain/`)**: Pure core business rules (Entities like Session, Turn, CVProfile).
2. **Ports (`ports/`)**: Interfaces that abstract databases or external services.
3. **Application (`application/usecases/`)**: The use-cases coordinating logic (e.g., `process_next_turn`, `start_interview`).
4. **Adapters (`adapters/`)**: Concrete implementations of ports (e.g., SQLite repositories, Mock LLMs).
5. **API (`api/`)**: Web endpoints routing HTTP requests directly to use-cases.

## Data Flow
Frontend (Next.js) -> HTTP FastAPI Route -> Application UseCase -> (Reads DB Port, calls AI Port, Writes DB Port) -> Response to Frontend.
