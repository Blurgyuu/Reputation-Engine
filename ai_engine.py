"""AI classification, noise-filtering, and tone-matched reply engine.

Supports live Gemini Flash REST API when a key is configured, and falls back
to a zero-cost deterministic local classifier/generator so the app works
immediately out of the box with $0 API spend.
"""

import json
import urllib.error
import urllib.request


OPERATIONAL_RULES = [
    (
        "Wait Time",
        ["wait", "late", "delay", "minutes", "hour", "behind", "slow", "tardy", "appointment time"],
        "Operational bottleneck: appointment wait-time delay reported.",
        "Enable automated SMS/WhatsApp delay alerts whenever a provider runs >10 minutes behind.",
    ),
    (
        "Post-Visit Comms",
        ["instruction", "receipt", "invoice", "call twice", "email", "follow up", "follow-up", "confirm", "schedule", "booking", "booked", "phone", "answer"],
        "Communication gap: missed follow-up, instructions, or booking confirmation.",
        "Automate post-visit care PDFs, receipts, and booking confirmations via email/WhatsApp.",
    ),
    (
        "Billing & Pricing Clarity",
        ["charge", "charged", "double", "billing", "hidden fee", "surprise", "refund", "insurance"],
        "Billing workflow error: unexpected charge or unclear invoice breakdown.",
        "Send an itemized pre-visit estimate before treatment and verify checkout totals.",
    ),
    (
        "Cleanliness & Hygiene",
        ["dirty", "stain", "trash", "unclean", "hygiene", "sanit", "smelled bad", "smelly", "dust"],
        "Facility hygiene flag: cleanliness concern requires immediate staff check.",
        "Add a 2-minute room-turnover checklist between patient visits.",
    ),
    (
        "Staff Conduct",
        ["rude", "ignored", "dismissive", "unprofessional", "attitude", "argued"],
        "Service conduct issue: front-desk or provider interaction felt dismissive.",
        "Review check-in/check-out greeting scripts with the team in weekly huddle.",
    ),
]

NOISE_KEYWORDS = [
    "scent", "music", "chair", "color", "decor", "vibe", "playlist", "magazine",
    "expensive", "pricey", "groupon", "cheap", "parking", "traffic", "taste", "style",
    "cold ac", "lighting", "paint",
]


def _classify_locally(author: str, rating: int, content: str, clinic_name: str, tone: str) -> dict:
    text = content.lower()

    # 5-star or high praise with no operational complaint keywords
    matched_rule = None
    for area, keywords, reason, fix in OPERATIONAL_RULES:
        if any(kw in text for kw in keywords):
            matched_rule = (area, reason, fix)
            break

    if rating >= 4 and not matched_rule:
        category = "praise"
        issue_area = "Service Praise"
        filter_reason = f"{rating}-star positive feedback — ready for social media showcase."
        suggested_fix = ""
        if tone == "Luxury Med-Spa":
            reply = (
                f"Thank you so much, {author}, for your wonderful {rating}-star review of {clinic_name}. "
                "We are delighted you enjoyed an elevated, seamless visit and look forward to welcoming you back soon."
            )
        elif tone == "Friendly & Casual":
            reply = (
                f"Yay, thank you {author}! Hearing you loved your visit at {clinic_name} made our whole team's day. "
                "Can't wait to see you next time!"
            )
        else:
            reply = (
                f"Thank you, {author}, for taking the time to leave a {rating}-star review for {clinic_name}. "
                "We truly appreciate your trust in our team and look forward to seeing you again!"
            )
        return {
            "category": category,
            "issue_area": issue_area,
            "filter_reason": filter_reason,
            "suggested_fix": suggested_fix,
            "ai_reply": reply,
        }

    if matched_rule:
        area, reason, fix = matched_rule
        reply = (
            f"Hi {author}, thank you for sharing this feedback with {clinic_name}. "
            f"We take {area.lower()} seriously and are actively addressing this with our team so every visit feels smooth. "
            "Please message us directly so we can take care of you on your next visit."
        )
        return {
            "category": "actionable",
            "issue_area": area,
            "filter_reason": reason,
            "suggested_fix": fix,
            "ai_reply": reply,
        }

    # Otherwise treat low/mid subjective reviews as personal taste noise
    is_noise_kw = any(kw in text for kw in NOISE_KEYWORDS)
    reason = (
        "Subjective preference (atmosphere/pricing taste) rather than a clinical or operational defect."
        if is_noise_kw or rating <= 3
        else "General impression without a specific actionable operational failure."
    )
    reply = (
        f"Hi {author}, thank you for visiting {clinic_name} and sharing your thoughts. "
        "We appreciate every perspective as we work to give all guests a comfortable, high-quality experience."
    )
    return {
        "category": "noise",
        "issue_area": "Personal Taste",
        "filter_reason": reason,
        "suggested_fix": "",
        "ai_reply": reply,
    }


def _classify_with_gemini(
    api_key: str, author: str, rating: int, content: str, clinic_name: str, tone: str
) -> dict | None:
    prompt = (
        f"You are an AI Reputation Manager for '{clinic_name}'. Tone: {tone}.\n"
        f"Analyze this Google review:\n"
        f"- Author: {author}\n- Rating: {rating}/5\n- Review: {content}\n\n"
        "Return ONLY valid JSON with these exact keys:\n"
        '{\n'
        '  "category": "praise" | "actionable" | "noise",\n'
        '  "issue_area": short 2-3 word label (e.g. "Wait Time", "Post-Visit Comms", "Personal Taste", "Service Praise"),\n'
        '  "filter_reason": 1 sentence explaining why it is actionable operational feedback, personal-taste noise, or 5-star praise,\n'
        '  "suggested_fix": concrete 1-sentence operational fix if category is "actionable", otherwise empty string "",\n'
        '  "ai_reply": polite, tone-matched public Google review reply (2-3 sentences)\n'
        '}'
    )
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={api_key}"
    )
    body = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
        }
    ).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            if parsed.get("category") in {"praise", "actionable", "noise"} and parsed.get("ai_reply"):
                return {
                    "category": parsed["category"],
                    "issue_area": str(parsed.get("issue_area", "General")),
                    "filter_reason": str(parsed.get("filter_reason", "")),
                    "suggested_fix": str(parsed.get("suggested_fix", "")) if parsed["category"] == "actionable" else "",
                    "ai_reply": str(parsed["ai_reply"]),
                }
    except (urllib.error.URLError, KeyError, IndexError, json.JSONDecodeError, TimeoutError):
        return None
    return None


def analyze_review(
    author: str, rating: int, content: str, clinic_name: str, tone: str, gemini_api_key: str = ""
) -> tuple[dict, str]:
    """Analyze a review and return (result_dict, engine_used)."""
    if gemini_api_key.strip():
        live = _classify_with_gemini(gemini_api_key.strip(), author, rating, content, clinic_name, tone)
        if live:
            return live, "gemini-2.5-flash"
    return _classify_locally(author, rating, content, clinic_name, tone), "local-zero-cost"
