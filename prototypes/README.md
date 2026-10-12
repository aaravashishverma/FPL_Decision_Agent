# Prototypes

Early experiments kept for reference. Nothing in `src/` imports from here.

- `v0.py` - first API-to-LLM pipeline (top 5 midfielders sent to Gemini).
- `tools/` - small lookup functions (fixtures, player stats, price changes, entry) that may become agent tools in Phase 5.

These need extra packages that the main project does not: `pip install google-genai python-dotenv`.
`v0.py` also expects a `GEMINI_API_KEY` in a local `.env` file.
