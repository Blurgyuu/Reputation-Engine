"""AI classification, noise-filtering, and tone-matched reply engine (Spanish-first for Colombia)."""

import json
import urllib.error
import urllib.request


OPERATIONAL_RULES = [
    (
        "Tiempo de Espera",
        [
            "espera", "esperar", "esperé", "espere", "tarde", "retraso", "demora", "demoraron", "minutos", "hora", "lento",
            "wait", "waited", "late", "delay", "minutes", "hour", "behind", "slow", "tardy",
        ],
        "Cuello de botella operativo: se reportó demora en el tiempo de espera.",
        "Enviar un aviso automático por WhatsApp cuando la agenda lleve más de 10 minutos de retraso.",
    ),
    (
        "Seguimiento Post-Cita",
        [
            "instrucciones", "recibo", "factura", "llamé", "llame", "correo", "confirmar", "confirmaron", "agendar", "contestaron", "seguimiento",
            "instruction", "receipt", "invoice", "call twice", "email", "follow up", "follow-up", "confirm", "schedule", "booking", "booked", "phone", "answer",
        ],
        "Falla de comunicación: faltó confirmación, factura o indicaciones post-consulta.",
        "Automatizar el envío de cuidados post-cita y factura por WhatsApp/correo al cierre de cada consulta.",
    ),
    (
        "Facturación y Precios Claros",
        [
            "cobro", "cobraron", "cobran", "doble", "cargo oculto", "sorpresa", "reembolso", "seguro",
            "charge", "charged", "double", "billing", "hidden fee", "surprise", "refund", "insurance",
        ],
        "Error en cobro o facturación: cargo inesperado o falta de claridad previa.",
        "Entregar presupuesto detallado por escrito antes del procedimiento y verificar el cobro en caja.",
    ),
    (
        "Limpieza e Higiene",
        [
            "sucio", "sucia", "sucios", "sucias", "mugre", "cochino", "cochina", "mancha", "basura", "limpieza", "desaseado", "desaseo", "mal olor", "olía mal", "huele mal", "polvo", "desorden",
            "dirty", "stain", "trash", "unclean", "hygiene", "sanit", "smelled bad", "smelly", "dust", "filthy", "messy",
        ],
        "Alerta de higiene: se reportó suciedad o falta de limpieza en las instalaciones.",
        "Implementar una lista de chequeo de 2 minutos para desinfección y orden entre cada paciente.",
    ),
    (
        "Atención del Personal",
        [
            "grosero", "grosera", "maleducado", "ignoraron", "desagradable", "actitud", "antipático", "antipatico", "mal trato", "trataron mal",
            "rude", "ignored", "dismissive", "unprofessional", "attitude", "argued",
        ],
        "Falla en servicio al cliente: trato poco amable o falta de atención en recepción/consulta.",
        "Repasar protocolo de bienvenida y empatía con el equipo en la reunión semanal.",
    ),
]

NOISE_KEYWORDS = [
    "aroma", "música", "musica", "silla", "sillas", "decoración", "decoracion",
    "caro", "costoso", "gusto", "estilo", "aire acondicionado", "frío", "iluminación",
    "scent", "music", "chair", "color", "decor", "vibe", "playlist", "magazine",
    "expensive", "pricey", "groupon", "cheap", "parking", "traffic", "taste", "style",
]


def _classify_locally(author: str, rating: int, content: str, clinic_name: str, tone: str) -> dict:
    text = content.lower()

    matched_rule = None
    for area, keywords, reason, fix in OPERATIONAL_RULES:
        if any(kw in text for kw in keywords):
            matched_rule = (area, reason, fix)
            break

    if rating >= 4 and not matched_rule:
        if tone == "Clínica de Lujo":
            reply = (
                f"Muchas gracias, {author}, por tu excelente calificación de {rating} estrellas para {clinic_name}. "
                "Nos encanta brindarte una experiencia impecable y de alto nivel. ¡Será un placer recibirte de nuevo!"
            )
        elif tone == "Cercano y Amigable":
            reply = (
                f"¡Mil gracias, {author}! Qué alegría leer tu reseña de {rating} estrellas sobre {clinic_name}. "
                "¡Te esperamos pronto por acá!"
            )
        else:
            reply = (
                f"¡Muchas gracias, {author}, por tu reseña de {rating} estrellas para {clinic_name}! "
                "Apreciamos mucho tu confianza en nuestro equipo y esperamos verte pronto."
            )
        return {
            "category": "praise",
            "issue_area": "Elogio del Servicio",
            "filter_reason": f"Reseña positiva de {rating} estrellas — lista para tarjeta de redes sociales.",
            "suggested_fix": "",
            "ai_reply": reply,
        }

    if matched_rule:
        area, reason, fix = matched_rule
        reply = (
            f"Hola {author}, muchas gracias por compartir esto con {clinic_name}. "
            f"Tomamos muy en serio el tema de {area.lower()} y ya lo estamos revisando con nuestro equipo para corregirlo de inmediato. "
            "Por favor escríbenos por mensaje directo o WhatsApp para atenderte personalmente en tu próxima visita."
        )
        return {
            "category": "actionable",
            "issue_area": area,
            "filter_reason": reason,
            "suggested_fix": fix,
            "ai_reply": reply,
        }

    is_noise_kw = any(kw in text for kw in NOISE_KEYWORDS)
    reason = (
        "Preferencia subjetiva (ambiente, decoración o comparación de precio); sin falla clínica ni operativa."
        if is_noise_kw or rating <= 3
        else "Comentario general sin un fallo operativo específico por corregir."
    )
    reply = (
        f"Hola {author}, gracias por visitar {clinic_name} y dejarnos tu opinión. "
        "Valoramos cada perspectiva mientras seguimos trabajando para ofrecer una experiencia cómoda y de excelente calidad."
    )
    return {
        "category": "noise",
        "issue_area": "Gusto Personal",
        "filter_reason": reason,
        "suggested_fix": "",
        "ai_reply": reply,
    }


def _classify_with_gemini(
    api_key: str, author: str, rating: int, content: str, clinic_name: str, tone: str
) -> dict | None:
    prompt = (
        f"Eres el Gestor de Reputación con IA de '{clinic_name}' en Colombia. Tono: {tone}.\n"
        f"Analiza esta reseña de Google:\n"
        f"- Autor: {author}\n- Calificación: {rating}/5\n- Reseña: {content}\n\n"
        "Responde ÚNICAMENTE con JSON válido en español usando exactamente estas claves:\n"
        '{\n'
        '  "category": "praise" | "actionable" | "noise",\n'
        '  "issue_area": etiqueta corta de 2-3 palabras en español (ej. "Tiempo de Espera", "Limpieza e Higiene", "Seguimiento Post-Cita", "Gusto Personal", "Elogio del Servicio"),\n'
        '  "filter_reason": 1 oración en español explicando por qué es mejora operativa real, ruido por gusto personal o elogio de 5 estrellas,\n'
        '  "suggested_fix": solución operativa concreta de 1 oración en español si category es "actionable", si no cadena vacía "",\n'
        '  "ai_reply": respuesta pública amable y acorde al tono (2-3 oraciones) en español colombiano natural\n'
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
