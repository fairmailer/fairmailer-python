# fairmailer (Python SDK)

Official zero-dependency Python SDK (Python 3.9+) for [FairMailer](https://fairmailer.com).

## Install

```sh
pip install fairmailer
```

## Quickstart

```python
import os
from fairmailer import FairMailer

mail = FairMailer(os.environ["FAIRMAILER_API_KEY"])

sent = mail.emails.send(
    {
        "from": "Receipts <orders@yourdomain.com>",
        "to": "customer@example.com",
        "subject": "Receipt #42",
        "text": "Thanks for your order.",
        "tags": {"type": "receipt"},
        "attachments": [
            {
                "filename": "receipt.pdf",
                "content": b"%PDF-1.4 ...",
                "content_type": "application/pdf",
            }
        ],
    },
    idempotency_key="receipt-42",
)
print(sent["id"], sent["status"])
```

## Send with a hosted template

```python
mail.templates.create(
    {
        "id": "welcome",
        "name": "Welcome",
        "subject": "Welcome to {{app_name}}, {{name}}",
        "html": "<p>Hi {{name}}, welcome aboard!</p>",
    }
)

mail.emails.send(
    {
        "from": "App <hello@yourdomain.com>",
        "to": "user@example.com",
        "template_id": "welcome",
        "variables": {"app_name": "Acme", "name": "Alex"},
    }
)
```

## Batch send & webhook verification

```python
from fairmailer import verify_webhook

mail.emails.send_batch([
    {"from": "hello@yourdomain.com", "to": "a@example.com", "subject": "Hi A", "text": "Hello A"},
    {"from": "hello@yourdomain.com", "to": "b@example.com", "subject": "Hi B", "text": "Hello B"},
])

valid = verify_webhook(os.environ["WEBHOOK_SECRET"], request.headers, raw_body)
```

## Pricing & Hard Spend Caps

FairMailer enforces hard monthly send caps with **$0 automatic overage fees** (sending pauses at your plan cap instead of generating surprise bills):

| Plan | Price | Monthly Allowance | Delivery Logs |
| --- | --- | --- | --- |
| **Free** | $0/mo | 1,000 live emails/mo (50/day after DNS verification) | 14 days |
| **Indie** | $5/mo | 15,000 emails/mo | 30 days |
| **Startup** | $10/mo | 35,000 emails/mo | 30 days |
| **Growth** | $25/mo | 80,000 emails/mo | 30 days |
| **Enterprise** | $69/mo | 200,000 emails/mo | 30 days |

## Scope & Compliance

- **Transactional email only:** Built for sign-in codes, receipts, password resets, and account updates — not bulk marketing blasts or cold outreach.
- **Honest compliance boundary:** FairMailer does **not** hold HIPAA BAA, PCI DSS, or SOC 2 Type II certifications today.

## Guides

- [Python Transactional Email Guide](https://fairmailer.com/guides/python-transactional-email) — end-to-end setup, templates, batch sends, and webhook signature verification.

## Related FairMailer Repositories & Tools

- [fairmailer/fairmailer-node](https://github.com/fairmailer/fairmailer-node) — Official Node.js & TypeScript SDK (`npm install fairmailer`)
- [fairmailer/fairmailer-python](https://github.com/fairmailer/fairmailer-python) — Official Python SDK (`pip install fairmailer`)
- [fairmailer/fairmailer-mcp](https://github.com/fairmailer/fairmailer-mcp) — Official MCP server (`npx fairmailer-mcp`)
- [fairmailer/fairmailer-smtp](https://github.com/fairmailer/fairmailer-smtp) — Local SMTP-to-HTTP relay bridge (`npx fairmailer-smtp`)
- [fairmailer/fairmailer-ai-agents](https://github.com/fairmailer/fairmailer-ai-agents) — Plugins for Claude Code, Codex, and Gemini CLI + multi-language examples
- [fairmailer/fairmailer-salesforce](https://github.com/fairmailer/fairmailer-salesforce) — Free open-source Salesforce 2GP Unlocked Package (`04tgK000000gbCrQAI`)
- Free no-signup tools: [DNS / SPF / DMARC Checker](https://fairmailer.com/tools/dns-check) · [Salesforce SPF Generator](https://fairmailer.com/tools/spf-generator) · [Docs](https://fairmailer.com/docs)

## License

MIT. See [LICENSE](LICENSE).
