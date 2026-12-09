"""Grounded RAG assistant for Nyxora — pure standard library (no sklearn / numpy).

Retrieval over approved secret-handling policies and incident runbooks. It answers "what do I
do about this?" from a small, auditable knowledge base, and it NEVER stores or echoes a real
secret value. Used in two places:
  - the pop-up alert, to attach "what to do next" guidance to a detected secret;
  - the dashboard Assistant, to answer security questions.

Extractive by design: it returns the most relevant approved passages. No external model needed.
"""
from __future__ import annotations
import math
import re
from collections import Counter

# Approved, auditable knowledge. Edit these for your own org; nothing here is a secret.
DOCS = [
    ("Secret handling policy",
     "API keys, access tokens, passwords, private keys and secret keys are sensitive. Do not paste "
     "live credentials into public AI assistants such as ChatGPT or Claude, into tickets, source "
     "code or logs. When a credential is detected, block or redact the prompt before it is sent."),
    ("Leaked production credential — response runbook",
     "If a real credential may have been exposed: 1) stop or redact the outgoing prompt; 2) find the "
     "owning service and the credential owner; 3) revoke or rotate the credential in the provider "
     "console; 4) inspect audit and usage logs for unexpected activity; 5) update the secret manager "
     "and dependent services; 6) document the incident without copying the secret into the ticket."),
    ("API key exposure",
     "An exposed API key (OpenAI, Anthropic, Google, AWS, Stripe, GitHub, Slack) should be rotated "
     "immediately. Treat it as compromised once it has left a trusted system. Generate a new key, "
     "update the services that use it, then revoke the old key and watch for unauthorized use."),
    ("Password exposure",
     "A leaked password must be changed everywhere it is used. Enable multi-factor authentication, "
     "check for reuse across systems, and review recent sign-in activity for the affected account."),
    ("Database credential exposure",
     "A leaked database connection string or password can expose customer data. Rotate the database "
     "password, restrict network access, review query and access logs, and confirm backups are intact."),
    ("Private key exposure",
     "A leaked private key (SSH, TLS or signing key) is critical. Revoke and reissue the key pair, "
     "rotate any certificates it signed, and remove the exposed key from every host and repository."),
    ("False positive handling",
     "If a detector flags a placeholder, example or synthetic value, verify it is explicitly test-only "
     "and that the rule matches the intended provider format. Do not mark a finding safe just because "
     "a string looks unusual. Use allowlists narrowly and never allowlist a real secret."),
    ("Data minimization and privacy",
     "Store incident metadata, not full prompt contents. Never place raw secrets in embeddings, vector "
     "databases, LLM prompts, analytics or logs. Keep access to the credential inventory restricted and "
     "apply least privilege."),
]

# Which knowledge passage to lead with for each detector rule id (from scanner.py).
RULE_GUIDANCE = {
    "private-key": "Private key exposure",
    "github": "API key exposure", "openai": "API key exposure", "anthropic": "API key exposure",
    "stripe": "API key exposure", "slack": "API key exposure", "google": "API key exposure",
    "aws": "API key exposure", "jwt": "API key exposure",
    "database": "Database credential exposure",
    "assignment": "Secret handling policy",
}

_WORD = re.compile(r"[a-z0-9]+")


def _tokens(text: str):
    return _WORD.findall(text.lower())


class RAG:
    def __init__(self):
        self.docs = DOCS
        self.N = len(DOCS)
        self.doc_tokens = [_tokens(t + " " + b) for t, b in DOCS]
        df = Counter()
        for toks in self.doc_tokens:
            for w in set(toks):
                df[w] += 1
        self.idf = {w: math.log((1 + self.N) / (1 + c)) + 1 for w, c in df.items()}
        self.vecs = [self._vec(toks) for toks in self.doc_tokens]

    def _vec(self, toks):
        tf = Counter(toks)
        v = {w: (c / len(toks)) * self.idf.get(w, 0) for w, c in tf.items()} if toks else {}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {w: x / norm for w, x in v.items()}

    def _cos(self, a, b):
        small, big = (a, b) if len(a) < len(b) else (b, a)
        return sum(x * big.get(w, 0) for w, x in small.items())

    def retrieve(self, question: str, top_k: int = 3):
        q = self._vec(_tokens(question))
        if not q:
            return []
        scored = sorted(((self._cos(q, self.vecs[i]), i) for i in range(self.N)), reverse=True)
        return [(self.docs[i][0], self.docs[i][1], round(s, 4)) for s, i in scored[:top_k] if s > 0]

    def ask(self, question: str, top_k: int = 3):
        hits = self.retrieve(question, top_k)
        if not hits:
            return {"answer": "No matching guidance found in the Nyxora knowledge base.",
                    "sources": [], "mode": "retrieval-only"}
        answer = "\n\n".join(f"**{t}**: {b}" for t, b, _ in hits)
        return {"answer": answer,
                "sources": [{"title": t, "score": s} for t, b, s in hits],
                "mode": "retrieval-only"}

    def guidance_for_rules(self, rule_ids):
        """Short next-step guidance for a set of detected rule ids (for the pop-up)."""
        titles, seen = [], set()
        for rid in rule_ids:
            t = RULE_GUIDANCE.get(rid, "Secret handling policy")
            if t not in seen:
                seen.add(t); titles.append(t)
        picked = [(t, b) for (t, b) in self.docs if t in titles][:2]
        if not picked:
            picked = [self.docs[0]]
        return "\n\n".join(f"• {t}: {b}" for t, b in picked)


rag = RAG()
