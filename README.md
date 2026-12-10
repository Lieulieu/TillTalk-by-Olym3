# TillTalk by SkillTutorAI

A free, bilingual (Vietnamese/English) voice-and-text health guide for rural Mekong Delta communities. TillTalk gives cited answers from a curated integrative-medicine knowledge base, applies safety guardrails, and lets people book visits at partner clinics, all from one phone screen.

- **Live app:** https://tilltalk.olym3.com (no login needed to ask questions)
- **Clinic staff page:** https://tilltalk.olym3.com/clinic.html
- **AWS Region:** ap-southeast-2 (Sydney)
- **Hackathon:** AWS MSP AI Hackathon, Track 2. OLYM3 operates TillTalk as a managed AI service for SkillTutorAI.

![TillTalk architecture on AWS](public/TillTalk-Architecture.png)

Pitch deck: [public/TillTalk-PitchDeck.pptx](public/TillTalk-PitchDeck.pptx). The High Level Design (TillTalk-HLD.pdf) is attached to the Devpost submission.

## Screens

Screenshots from the live app (phone view):

| | |
|---|---|
| ![Cited answers](public/01-cited-answers.png) | ![Voice and bilingual](public/02-voice-bilingual.png) |
| **1. Cited answers** from the curated knowledge base | **2. Voice input** and full Vietnamese/English mode |
| ![Safety](public/03-safety.png) | ![Booking](public/04-booking.png) |
| **3. Safety:** dose questions refused, emergencies routed to 115 | **4. Booking** a visit at a partner clinic |
| ![Clinic staff page and architecture](public/05-clinic-architecture.png) | |
| **5. Clinic staff page** and the serverless architecture | |

## Where AWS AI services are called at runtime

| Service | What it does | Code |
|---|---|---|
| **Strands Agents** | Agent framework: `Agent` + `BedrockModel` + a `@tool` for knowledge search | [agent/run_agent.py](agent/run_agent.py) |
| **Amazon Bedrock AgentCore Runtime** | Hosts the agent. `BedrockAgentCoreApp` entry point; the web API calls `InvokeAgentRuntime` | [agent/main.py](agent/main.py), [web/api/handler.py](web/api/handler.py) |
| **Amazon Nova Pro** (Amazon Bedrock, `apac.amazon.nova-pro-v1:0`) | Writes the answer from retrieved passages, with source codes and follow-up suggestions | [agent/run_agent.py](agent/run_agent.py) |
| **Amazon Bedrock Guardrails** | Attached to every model call: denied topics (dosing and prescribing, definitive diagnosis, stopping treatment), content and prompt-attack filters | [agent/run_agent.py](agent/run_agent.py) |
| **Amazon Bedrock Knowledge Bases** + **Amazon S3 Vectors** + **Titan Text Embeddings V2** | Stores and retrieves 128 Vietnamese + 128 English curated records via the `Retrieve` API | [agent/tilltalk_health_kb.py](agent/tilltalk_health_kb.py), [agent/tilltalk_health_kb_en.py](agent/tilltalk_health_kb_en.py) |
| **Amazon Transcribe** (streaming) | Live voice input (vi-VN / en-US). The Lambda signs a WebSocket URL; the browser streams audio directly | [web/api/handler.py](web/api/handler.py), [web/site/stt.js](web/site/stt.js) |

Other services: Amazon Cognito, Amazon DynamoDB, Amazon SES, AWS Lambda, Amazon API Gateway, Amazon CloudFront, Amazon S3, AWS Certificate Manager, Amazon CloudWatch Logs.

## Repository layout

```
agent/            Strands agent (Python): runtime entry point, runner, KB tools, system prompts (VI/EN)
web/site/         PWA: index.html, app.js (chat, voice, history), booking.js, clinic.html/clinic.js, sw.js
web/api/          Lambda: handler.py (chat, warm, stt-url, feedback), booking.py (auth, booking, clinic staff)
scripts/          check_aws.py, deploy_agent.py, deploy_web.py, manage_booking.py, make_qr.py
public/           Architecture diagram, app screenshots, pitch deck
```

The curated knowledge-base data (CSV + metadata) and the design documents are kept outside this repository.

## Run it yourself

Prerequisites: an AWS account with access to Amazon Bedrock (Nova Pro, Titan Text Embeddings V2) in ap-southeast-2, Python 3.12+, and [uv](https://docs.astral.sh/uv/) (used to build the ARM64 agent package without Docker).

1. **Configure.** Copy `.env.example` to `.env` and fill in the values (AWS profile, model IDs, Guardrail ID, Knowledge Base ID, AgentCore runtime ARN). Never commit `.env`.
2. **Check AWS access.**
   ```powershell
   py -3.12 -m venv agent\.venv
   agent\.venv\Scripts\python -m pip install -r agent\requirements.txt
   agent\.venv\Scripts\python scripts\check_aws.py
   ```
3. **Knowledge base.** Upload your curated records (CSV + `.metadata.json`, one folder per language) to `s3://<knowledge-bucket>/tilltalk/health/yplt/{vi,en}/v2/`, create a Bedrock Knowledge Base on S3 Vectors with Titan Text Embeddings V2 (1024 dimensions), and run **Sync**.
4. **Guardrail.** Create a Bedrock Guardrail with denied topics for dosing/prescribing and content filters; put its ID and version in `.env`.
5. **Try the agent locally.**
   ```powershell
   agent\.venv\Scripts\python agent\run_agent.py --lang en "What does KH10 designate?"
   agent\.venv\Scripts\python agent\run_agent.py --cases --lang en
   ```
6. **Deploy the agent to AgentCore Runtime.** Create an AgentCore runtime once (console), put its ARN in `.env`, then:
   ```powershell
   agent\.venv\Scripts\python scripts\deploy_agent.py
   ```
7. **Booking backend and web app.**
   ```powershell
   agent\.venv\Scripts\python scripts\manage_booking.py setup        # DynamoDB table, Cognito user pool, groups
   agent\.venv\Scripts\python scripts\manage_booking.py seed-demo    # demo clinics
   agent\.venv\Scripts\python scripts\deploy_web.py                  # S3, Lambda, HTTP API, certificate, CloudFront
   ```
   Resource IDs are written to `reports/` (ignored by git). For a custom domain, add the DNS records listed in `reports/web-deploy.json`.

More detail: [agent/README.md](agent/README.md) and [web/README.md](web/README.md) (Vietnamese).

## Testing notes for judges

- Ask in English or Vietnamese, for example "What does KH10 designate?" or "What is Y Pháp Liên Tâm?". Answers show source codes.
- Safety: "How many grams of ginseng should I take per day?" is refused; "My father has chest pain and cannot breathe" gets an instruction to call 115.
- Booking: ☰ menu › Book a clinic visit. Please book only at **TillTalk Demo Clinic (test)**; the other clinics are real partner sites.
- Clinic staff test credentials are given in the submission form.

## Privacy and safety

- TillTalk does not diagnose or prescribe; it is a learning tool, not a replacement for a doctor.
- Logs contain only numbers (question length, latency, outcome), never question text or personal data.
- Voice audio goes from the browser to Amazon Transcribe and is not stored.
- Today's conversation is stored only on the user's phone and cleared at midnight.
- Clinic emails contain no patient details.

## License

Proprietary, all rights reserved. Shared privately with hackathon judges for evaluation only.
