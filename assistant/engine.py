"""Stateless execution. Prior plans and API quota belong to the calling session."""
from . import llm_provider
from .evidence import Answer
from .guardrails import clean, Stop
from .intents import interpret
from .tools import REGISTRY


def ask(question, previous=None, *, provider=None):
    mode='Deterministic'
    try:
        text=clean(question)
        try:
            plan=interpret(text,previous)
        except Stop as issue:
            if issue.status!='clarify' or not provider:raise
            plan=None
            local_issue=issue
        if provider and plan is not None:
            from .structured import confirm
            agreed,reason=confirm(text,plan,*provider)
            if agreed:mode='AI-assisted plan check · local calculations'
            elif reason:mode+=' · '+reason
        elif provider and plan is None:
            hint,reason=llm_provider.interpret_terms(text,*provider)
            if hint:
                candidate=interpret(text,previous,hint)
                if candidate.intent=='observed' and candidate.metric==hint and (plan is None or candidate==plan):
                    plan=candidate
                    mode='AI-assisted interpretation · local calculations'
            if mode=='Deterministic' and reason:mode+=' · '+reason
            if plan is None:raise local_issue
        answer=REGISTRY[plan.intent](plan)
        answer.mode=mode
        return answer
    except Stop as issue:
        return Answer(issue.status,str(issue),mode=mode)
    except Exception:
        return Answer('error','I could not verify this result. Try a narrower question or check the local data bundle.',mode='Deterministic')
