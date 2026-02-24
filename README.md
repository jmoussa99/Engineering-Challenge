# Voice Bot — Pretty Good AI Engineering Challenge

An automated voice bot that calls the Pretty Good AI test line and simulates patient scenarios to test the AI agent.

## Setup

1. Clone the repo and create a virtual environment:

   ```bash
   cd voice-bot
   python -m venv venv
   source venv/bin/activate   # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. Create a test account at [pgai.us/athena](https://pgai.us/athena) and use the number and details from the text file they provide.

3. Copy environment variables and fill in your API keys:

   ```bash
   cp .env.example .env
   # Edit .env with your Twilio, Deepgram, and OpenAI credentials.
   # Set TEST_LINE_NUMBER to the number from Athena (e.g. +16156451400).
   ```

4. Expose your local server to the internet (required for Twilio webhooks):

   ```bash
   ngrok http 8000
   # Set BASE_URL in .env to your ngrok URL (e.g. https://abc123.ngrok.io)
   ```

## Running

1. Start the server in one terminal (run from the **voice-bot** directory):

   ```bash
   cd voice-bot
   source venv/bin/activate   # Windows: venv\Scripts\activate
   uvicorn server:app --host 0.0.0.0 --port 8000
   ```

2. In another terminal, run a single scenario or all scenarios:

   ```bash
   # Run one scenario by name
   python main.py run simple_appointment

   # Run all scenarios (10+ calls)
   python main.py run --all

   # Analyze transcripts and generate bug report
   python main.py analyze
   ```

## Environment Variables

See `.env.example` for all required keys.

## Deliverables

- **Transcripts**: Saved in `transcripts/` (both sides of each conversation).
- **Bug report**: Generated in `reports/BUG_REPORT.md` after running `python main.py analyze`.
