"""RepoLens rule-aware debugging intelligence."""

RULE_GUIDANCE = {
    "BLE001": {
        "title": "Overly broad exception handling",
        "cause": (
            "The code catches Exception, which can hide unrelated programming "
            "errors instead of handling only the expected failure."
        ),
        "impact": (
            "Unexpected errors may be silently ignored, making failures "
            "harder to diagnose."
        ),
        "recommendation": (
            "Catch the specific exception expected from this operation. "
            "Keep a broad exception handler only when there is a deliberate "
            "reason to handle every exception."
        ),
    },
    "F401": {
        "title": "Unused import",
        "cause": (
            "A module or symbol is imported but is not used in this file."
        ),
        "impact": (
            "Unused imports add unnecessary dependencies and make code "
            "harder to maintain."
        ),
        "recommendation": (
            "Remove the import if it is unnecessary, or use it if the "
            "missing reference was intentional."
        ),
    },
    "F841": {
        "title": "Unused local variable",
        "cause": (
            "A local variable receives a value that is never subsequently used."
        ),
        "impact": (
            "This can indicate dead code, an incomplete operation, or "
            "an unnecessary assignment."
        ),
        "recommendation": (
            "Remove the assignment if unnecessary, or use the variable "
            "if the value was intended to affect program behaviour."
        ),
    },
    "I001": {
        "title": "Unsorted imports",
        "cause": (
            "The import block does not follow the configured import ordering."
        ),
        "impact": (
            "Inconsistent imports reduce readability and make code reviews "
            "less predictable."
        ),
        "recommendation": (
            "Use Ruff's import sorter to organise the import block."
        ),
    },
    "E501": {
        "title": "Line too long",
        "cause": (
            "A source-code line exceeds the configured maximum line length."
        ),
        "impact": (
            "Long lines can make code harder to read and review."
        ),
        "recommendation": (
            "Split the expression into readable lines without changing "
            "its behaviour."
        ),
    },
    "B006": {
        "title": "Mutable default argument",
        "cause": (
            "A mutable object may be used as a function's default argument. "
            "Default objects are created once and can be shared between calls."
        ),
        "impact": (
            "Changes made during one call may unexpectedly affect later calls."
        ),
        "recommendation": (
            "Use None as the default and create the mutable object inside "
            "the function."
        ),
    },
    "B007": {
        "title": "Unused loop control variable",
        "cause": (
            "A loop variable is assigned but not used inside the loop body."
        ),
        "impact": (
            "This can indicate unnecessary iteration state or incomplete logic."
        ),
        "recommendation": (
            "Use an underscore-prefixed variable if the value is intentionally "
            "unused."
        ),
    },
    "RUF059": {
        "title": "Unused unpacked variable",
        "cause": (
            "A variable obtained through unpacking is never used."
        ),
        "impact": (
            "The unpacking may contain unnecessary variables or incomplete logic."
        ),
        "recommendation": (
            "Use the variable if required, or replace it with an underscore "
            "if intentionally unused."
        ),
    },
}


def explain_finding(finding, context):
    """Generate a structured explanation from a static-analysis finding."""

    code = str(finding.get("category", ""))
    guidance = RULE_GUIDANCE.get(code)

    if guidance:
        title = guidance["title"]
        cause = guidance["cause"]
        impact = guidance["impact"]
        recommendation = guidance["recommendation"]
        confidence = "rule-based"
    else:
        title = finding.get("message", "Static analysis finding")
        cause = (
            "The static analyser detected a pattern associated with this "
            "rule. More context may be required to establish its root cause."
        )
        impact = (
            "The practical impact depends on how this code is used."
        )
        recommendation = (
            "Review the highlighted source code and consult the rule "
            "documentation before changing program behaviour."
        )
        confidence = "limited"

    lines = context.get("lines", []) if isinstance(context, dict) else []

    return {
        "ok": True,
        "rule": code,
        "title": title,
        "cause": cause,
        "impact": impact,
        "recommendation": recommendation,
        "confidence": confidence,
        "location": {
            "file": finding.get("file", ""),
            "line": finding.get("line", 0),
        },
        "source_context": lines,
        "disclaimer": (
            "This is a static-analysis explanation, not proof of a runtime bug."
        ),
    }