# CCVID - 3-Layer Agent Architecture

An agent-based workflow system that separates concerns across three layers for maximum reliability and maintainability.

## Architecture Overview

**Layer 1: Directive (What to do)**
- SOPs written in Markdown, stored in `directives/`
- Define goals, inputs, tools/scripts, outputs, and edge cases

**Layer 2: Orchestration (Decision making)**
- AI agent handles intelligent routing
- Reads directives, calls execution tools, handles errors, updates directives

**Layer 3: Execution (Doing the work)**
- Deterministic Python scripts in `execution/`
- Handles API calls, data processing, file operations

## Setup

### 1. Clone and Navigate
```bash
cd CCVID
```

### 2. Create Python Virtual Environment
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables
```bash
cp .env.example .env
# Edit .env and add your API keys
```

### 5. Set up Google OAuth (if needed)
- Place your `credentials.json` file in the root directory
- The `token.json` will be generated on first OAuth flow

## Directory Structure

```
CCVID/
├── directives/          # Markdown SOPs (instructions)
├── execution/           # Python scripts (deterministic tools)
├── .tmp/               # Temporary/intermediate files (never commit)
├── .env                # Environment variables (never commit)
├── credentials.json    # Google OAuth credentials (never commit)
├── token.json          # Google OAuth token (never commit)
├── CLAUD.md            # Agent instructions
└── requirements.txt    # Python dependencies
```

## Usage

1. Create directives in `directives/` for your workflows
2. Create execution scripts in `execution/` for deterministic tasks
3. Let the AI agent orchestrate between directives and execution scripts
4. The system self-anneals: when errors occur, the agent fixes and improves the system

## Key Principles

- **Deliverables** live in cloud services (Google Sheets, Slides, etc.)
- **Intermediates** live in `.tmp/` and can be regenerated
- **Directives** are living documents that improve over time
- **Execution scripts** handle all deterministic operations
- **Self-annealing**: errors are learning opportunities to strengthen the system

## Development

When creating new scripts:
1. Check if a similar tool exists in `execution/`
2. Make scripts deterministic and well-commented
3. Update relevant directives with new capabilities
4. Test thoroughly before integration

For more details, see [CLAUD.md](CLAUD.md).
