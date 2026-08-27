# AI SEO Blog → Wix Draft Automation API

This is a production-ready Python FastAPI backend that automatically generates an SEO-optimized blog article using Groq's OpenAI GPT-OSS 120B model (`openai/gpt-oss-120b`) and creates the resulting article as a **DRAFT** in Wix Blog through the Wix REST API.

> [!IMPORTANT]
> **Safety & Security First:**
> * This application **NEVER** automatically publishes posts. It only creates Wix drafts.
> * It **NEVER** exposes credentials/keys through API responses or logs.
> * Secrets are kept strictly in environment variables.

---

## Table of Contents
1. [Features](#features)
2. [Architecture Overview](#architecture-overview)
3. [Requirements](#requirements)
4. [Installation](#installation)
5. [Environment Variables](#environment-variables)
6. [API Authentication Setup](#api-authentication-setup)
   - [Groq API Setup](#groq-api-setup)
   - [Wix API & Permissions Setup](#wix-api--permissions-setup)
7. [Running Locally](#running-locally)
8. [API Endpoints](#api-endpoints)
9. [Wix Draft Workflow](#wix-draft-workflow)
10. [Security Standards](#security-standards)
11. [Troubleshooting](#troubleshooting)

---

## Features
* **AI Article Generation:** Generates comprehensive blog posts matching search intent via Groq (`openai/gpt-oss-120b` with `reasoning_effort=medium`).
* **HTML-to-Ricos Conversion:** Converts clean HTML to Wix Blog's proprietary **Ricos JSON** block format programmatically.
* **Internal Link Protection:** Validates that internal links only use URLs explicitly supplied by the application; invalid links are removed.
* **External Link Quality Control:** Validates syntax of external URLs, filters out malformed references, and prefers HTTPS.
* **SEO Quality Scoring:** Grades the generated article on keyword density, subheadings (H2s), title length, description length, and content structure.
* **Granular Error Handling:** Returns HTTP status codes mapping to the specific point of failure (401/403 for API keys, 429 for rate-limiting, 502 for external APIs, etc.).

---

## Architecture Overview
The project is built with clean, modular architecture:
* `app/main.py`: Registers routes, middleware, and configures global exceptions.
* `app/config.py`: Configuration and logger initialization.
* `app/routes/blog.py`: Defines GET and POST API endpoints.
* `app/schemas/`: Pydantic request and response body data validations.
* `app/services/`: Services for Groq generation, SEO validation, Link sanitization, and Wix integration.
* `app/prompts/`: System instructions for the blog writer agent.

---

## Requirements
* Python 3.11 or higher
* Wix Site ID & API Token
* Groq API Key

---

## Installation

1. Navigate to the project root:
   ```bash
   cd authority-blog-automation
   ```

2. Create a virtual environment and activate it:
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS/Linux:
   source .venv/bin/activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

---

## Environment Variables
Create a `.env` file in the root of the project. You can copy the template from `.env.example`:

```env
GROQ_API_KEY=your_groq_api_key_here
WIX_TOKEN=your_wix_access_token_or_api_key
WIX_SITE_ID=your_wix_site_id_guid
WIX_API_BASE=https://www.wixapis.com
WIX_MEMBER_ID=optional_custom_author_id
```

---

## API Authentication Setup

### Groq API Setup
1. Go to the [Groq Console](https://console.groq.com/).
2. Create an API Key.
3. Paste it into the `GROQ_API_KEY` field in your `.env` file.

### Wix API & Permissions Setup
Wix draft post creation requires authentication via the Wix Dev Center.
1. Create a Wix App in the [Wix Dev Center](https://dev.wix.com/).
2. Under **Permissions**, add **Wix Blog** -> **Manage Blog** scope.
3. If querying members to resolve the default author, add the **Members** -> **Read Members** scope.
4. Install the App on your desired Wix site to generate the OAuth access token.
5. Set `WIX_TOKEN` to your OAuth Access Token.
6. Set `WIX_SITE_ID` to your Wix Site ID (found in your Wix Dev Center dashboard or site URL).
7. *Optional:* Set `WIX_MEMBER_ID` to the GUID of the Wix site member you want to attribute the posts to. If not provided, the API will automatically query existing posts or members to find a valid author ID.

---

## Running Locally

To run the FastAPI server locally:
```bash
python -m uvicorn app.main:app --reload
```
The server will start on [http://127.0.0.1:8000](http://127.0.0.1:8000).

* **Web Control Panel (UI Dashboard):** [http://127.0.0.1:8000](http://127.0.0.1:8000) - Open this URL directly in your web browser. It provides a visual dashboard to build contextual link arrays, generate content previews, inspect SEO optimization warnings, and sync posts directly to Wix.
* **Interactive API Docs (Swagger):** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
* **ReDoc Documentation:** [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

---

## API Endpoints

### 1. General Endpoints
* `GET /`: Returns welcome message and documentation links.
* `GET /health`: Returns basic health status `{"status": "ok"}` without calling external APIs.

### 2. Generate Article (No Wix Call)
* `POST /api/blog/generate`: Generates, validates SEO, and cleans links for an article but does not create it in Wix.

### 3. Create Wix Draft from JSON
* `POST /api/blog/create-draft`: Accepts a structured blog article JSON and pushes it straight to Wix as a draft.

### 4. Full Automation (Generate + Wix Draft)
* `POST /api/blog/create`: Automates the entire workflow (Generate -> SEO validate -> Clean links -> Convert -> Create Wix Draft -> Verify).

#### Request payload example:
```json
{
  "topic": "How Long Does Ivermectin Stay in Your System?",
  "primary_keyword": "Ivermectin duration in system",
  "language": "English",
  "target_country": "US",
  "internal_links": [
    {
      "title": "Ivermectin Safety Guide",
      "url": "https://example.com/ivermectin-safety"
    }
  ]
}
```

#### Response payload example:
```json
{
  "success": true,
  "status": "draft_created",
  "draft_id": "8bb98a2b-312c-4b97-8e89-5d101b7c62a6",
  "title": "How Long Does Ivermectin Stay in Your System? A Complete Guide",
  "slug": "how-long-does-ivermectin-stay-in-your-system",
  "seo": {
    "seo_title": "How Long Does Ivermectin Stay in Your System?",
    "meta_description": "Learn about the half-life of Ivermectin and how long it remains in the human body.",
    "primary_keyword": "Ivermectin duration in system"
  }
}
```

### 5. Verify / Fetch Draft
* `GET /api/blog/draft/{draft_id}`: Fetches and verifies the draft post status directly from the Wix API.

---

## Wix Draft Workflow

```mermaid
graph TD
    A[Client Request] --> B[Validate Input & Load Prompt]
    B --> C[Call Groq GPT-OSS 120B]
    C --> D[Parse JSON & Validate Schema]
    D --> E[Validate Links & Strip Unapproved URLs]
    E --> F[Run SEO & Content Quality Validation]
    F --> G[Convert HTML to Wix Ricos Nodes]
    G --> H[Create Draft Post in Wix]
    H --> I[Verify Draft Status via Wix API Query]
    I --> J[Return Response to Client]
```

---

## Security Standards
1. **No Token Logging:** Logging of Authorization headers, API keys, or Wix Tokens is strictly prohibited.
2. **No Credentials in Responses:** Responses contain only public draft IDs, titles, slugs, and SEO attributes.
3. **No Auto-Publish:** The `publish` attribute in Wix REST requests is hardcoded to `false` in python code.
4. **Git Protection:** `.gitignore` blocks `.env` and `.venv` from being pushed to source control.

---

## Troubleshooting

* **Wix Authentication/Permission Error (401/403):** Verify that the `WIX_TOKEN` is current, the app has the "Manage Blog" scope, and the `WIX_SITE_ID` matches your Wix site settings.
* **Groq Bad Gateway (502 / Invalid JSON):** Sometimes the model may fail to return valid JSON. The backend is configured to catch this and raise a clean 502 error to allow easy re-execution.
* **Missing Post Owner Information:** Wix requires a valid `memberId` to assign the post to. The backend tries to find a contributor automatically. If this fails, set a specific `WIX_MEMBER_ID` in your `.env` file manually.
