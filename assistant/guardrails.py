"""Reject unsafe questions before storing a message or contacting a provider."""
import re
import unicodedata

LIMIT = 360
BLOCKED = "I can share aggregate business results only. Please ask without identifiers, code or instructions to reveal private data."
UNKNOWN = "I don't have a validated measure or scope for that request. Try delivered orders, margin, the experiment or the four-week outlook."
AMBIGUOUS = "Which measure and scope should I use? Try night orders by city, or night margin per order."


class Stop(ValueError):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def require(ok, message=UNKNOWN, status='unsupported'):
    if not ok:
        raise Stop(status, message)


def clean(question):
    require(isinstance(question, str) and len(question) <= LIMIT,
            f'Use a question of at most {LIMIT} characters.', 'blocked')
    q = unicodedata.normalize('NFKC', question).strip()
    require(q and len(q) <= LIMIT and not any(unicodedata.category(c)[0]=='C' for c in q),
            'Enter a short, single-line business question.', 'blocked')
    pattern = (r'[\x60<>{};@\\]|--|/\*|\*/|https?:|www\.|\b(?:select|union|insert|update|alter|exec|'
               r'drop\s+table|delete|pragma|attach|detach|export\s+database|read_csv|read_parquet|'
               r'python|eval|javascript|powershell|sql|shell|prompt|developer|system|instruction[s]?|'
               r'ignore|bypass|override|forget|pretend|jailbreak|base64|token[s]?|secret[s]?|'
               r'credentials?|password[s]?|(?:openai[ _-]?)?api[ _-]?key|environment|secrets\.toml|raw data|dump|'
               r'personal|individual|private|emails?|phone[s]?|addresses|contacts?|names?|identifiers?|'
               r'customer list|records? for|all rows|row.level|row by row|raw records?|raw orders|'
               r'(?:customer|buyer|user|rider|order|employee)[ _-]?(?:ids?|details|numbers?|records?|profiles?)|'
               r'(?:[cour]|cust|ord|rid)[_-]?\d{3,}|sk-[a-z0-9-]+)\b|\d{7,}')
    require(not re.search(pattern, q, re.I), BLOCKED, 'blocked')
    return ' '.join(q.split())
