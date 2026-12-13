# Arzi documentation

## Architecture
- [System architecture diagram](architecture/diagrams/system-architecture.html): how a call flows from the phone or website through Sarvam to the Arzi server and DynamoDB
- [Tech stack](architecture/tech-stack.md) and its [diagram](architecture/diagrams/tech-stack.html)
- [Design system](architecture/design-system.md): brand, colour, type, spacing, motion, components, art, accessibility and voice for the landing page and the app

## Guides
- [How to start Arzi](guides/setup.md): settings, starting with Docker or uv, the Sarvam agent and phone number, troubleshooting
- [Deployment](guides/deployment.md): GitHub Actions to Lightsail, one-time AWS and GitHub setup, rollback, rotating secrets

## Plan
- [Arzi on Sarvam's hosted voice agent](plan/01-sarvam-hosted-design.md): the design for the 080 number, the website call and the call history
- [Build plan](plan/02-sarvam-hosted-build.md): the tasks that built it
- [Company portal](plan/04-company-portal.md): complaints from the first call to the employee's yes, the three agents, privacy
- [Employee list, caller check and privacy](plan/05-employee-list-and-privacy.md): Suno recognises employees, unidentified callers, and the caller's choice to stay private
- [Pre-recorded voice clips](plan/03-prerecorded-voice-clips.md): the website's fixed spoken lines as audio files (to build last)

## Reference
- [Sarvam AI: Voice Agents and model APIs](reference/sarvam-voice-agents.md): what Sarvam offers, limits, prices, phone numbers, MCP
- [Landing page design audit](reference/landing-design-audit.md): contrast failures, markup defects and landing/app drift, each with a measured fix

## Pitch
- [Pitch deck (PDF)](pitch/arzi-finale.pdf), exported from the PowerPoint source [arzi-finale.pptx](pitch/arzi-finale.pptx)

See also the [changelog](CHANGELOG.md).
