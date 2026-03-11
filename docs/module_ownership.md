# Module Ownership & Principles

To avoid module duplication and maintain clean boundaries, follow these guidelines:

## Modifying Logic
- If changing the standard interview state rules (e.g., validation logic, status progression), modify the **Domain**.
- If changing how the AI generates text/scores, modify the specific **Adapter**.
- If changing how the frontend calls endpoints, update the **API Routes** AND the `api_contract.md`.

## Data Storage
- Local data must ONLY be stored in `backend/storage/` (audio files, temporary CV PDFs, main SQLite DB).

## Adding New Features
- Always start by defining the Port interface if connecting to a new external provider.
- Implement a Mock Adapter first.
- Register the dependency in `core/dependencies.py`.
