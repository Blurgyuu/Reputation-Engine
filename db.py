"""SQLite database layer and seed data for the Local Reputation Engine (Colombia / Spanish)."""

import os
import sqlite3
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reputation.db")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create tables and seed initial demo clinic data if empty."""
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                clinic_name TEXT NOT NULL,
                clinic_handle TEXT NOT NULL,
                tone TEXT NOT NULL,
                brand_color TEXT NOT NULL,
                review_url TEXT NOT NULL,
                auto_reply INTEGER NOT NULL DEFAULT 1,
                gemini_api_key TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                author TEXT NOT NULL,
                rating INTEGER NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                category TEXT NOT NULL,         -- 'actionable', 'noise', 'praise'
                issue_area TEXT NOT NULL,
                filter_reason TEXT NOT NULL,
                suggested_fix TEXT NOT NULL,
                ai_reply TEXT NOT NULL,
                reply_status TEXT NOT NULL      -- 'posted', 'draft'
            );
            """
        )

        existing = conn.execute("SELECT COUNT(*) FROM settings").fetchone()[0]
        if existing == 0:
            conn.execute(
                """
                INSERT INTO settings (id, clinic_name, clinic_handle, tone, brand_color, review_url, auto_reply, gemini_api_key)
                VALUES (1, ?, ?, ?, ?, ?, 1, '')
                """,
                (
                    "Lumina MedSpa & Dental",
                    "@luminamedspa.co",
                    "Cálido y Profesional",
                    "#0f766e",
                    "https://g.page/r/luminamedspa/review",
                ),
            )

        rev_count = conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]
        if rev_count == 0:
            now = datetime.now()
            seed_reviews = [
                (
                    "Camila R.",
                    5,
                    "La Dra. Morales fue súper delicada durante mi blanqueamiento y me explicó cada paso. ¡Cero dolor y resultados increíbles!",
                    (now - timedelta(days=1, hours=3)).strftime("%Y-%m-%d %H:%M"),
                    "praise",
                    "Elogio del Servicio",
                    "Reseña positiva de 5 estrellas — lista para publicar en redes sociales.",
                    "",
                    "¡Muchas gracias, Camila! Nos alegra muchísimo saber que tuviste una experiencia cómoda y sin dolor con la Dra. Morales. ¡Te esperamos pronto!",
                    "posted",
                ),
                (
                    "Daniel M.",
                    2,
                    "El tratamiento estuvo bien, pero esperé 45 minutos después de mi cita de las 3:00 PM sin que recepción me avisara nada.",
                    (now - timedelta(days=2, hours=5)).strftime("%Y-%m-%d %H:%M"),
                    "actionable",
                    "Tiempo de Espera",
                    "Cuello de botella operativo: retraso de 45 minutos sin aviso al paciente.",
                    "Enviar un mensaje automático por WhatsApp si la agenda lleva más de 10 minutos de retraso.",
                    "Hola Daniel, gracias por tu comentario honesto. Esperar 45 minutos sin recibir aviso no es el estándar que manejamos. Ya estamos ajustando nuestras alertas en recepción para avisar por WhatsApp ante cualquier retraso.",
                    "posted",
                ),
                (
                    "Sofía V.",
                    3,
                    "El lugar es limpio, solo que no me encantó el aroma a lavanda de la entrada y las sillas de espera no son de mi estilo.",
                    (now - timedelta(days=2, hours=9)).strftime("%Y-%m-%d %H:%M"),
                    "noise",
                    "Gusto Personal",
                    "Preferencia estética subjetiva (aroma/sillas); no hay falla clínica ni operativa.",
                    "",
                    "Hola Sofía, gracias por visitar Lumina MedSpa & Dental y destacar la limpieza de nuestras instalaciones. Agradecemos tus comentarios y esperamos verte pronto.",
                    "posted",
                ),
                (
                    "Andrés G.",
                    5,
                    "La mejor limpieza facial y valoración de la ciudad. Agendé en línea en 2 minutos y salí con la piel radiante.",
                    (now - timedelta(days=3, hours=2)).strftime("%Y-%m-%d %H:%M"),
                    "praise",
                    "Elogio del Servicio",
                    "Reseña positiva de 5 estrellas — lista para publicar en redes sociales.",
                    "",
                    "¡Gracias, Andrés! Qué alegría saber que agendar en línea te resultó tan fácil y que saliste feliz con tu piel. ¡Nos vemos en tu próxima sesión!",
                    "posted",
                ),
                (
                    "Laura P.",
                    2,
                    "Nadie me envió las instrucciones de cuidado posterior ni mi factura al salir, y me tocó llamar dos veces al día siguiente.",
                    (now - timedelta(days=4, hours=4)).strftime("%Y-%m-%d %H:%M"),
                    "actionable",
                    "Seguimiento Post-Cita",
                    "Falla de proceso: faltó envío automático de cuidados post-cita y factura.",
                    "Activar envío automático de PDF de cuidados y factura por WhatsApp/correo al cerrar la cita.",
                    "Hola Laura, te pedimos mil disculpas por no enviarte tus indicaciones y factura al salir. Esta semana estamos automatizando el envío al cierre de cada consulta para que nunca tengas que volver a llamar.",
                    "posted",
                ),
                (
                    "Mateo L.",
                    3,
                    "Los precios son más altos que en el sitio de cupones de la esquina, aunque la atención del equipo fue amable.",
                    (now - timedelta(days=5, hours=6)).strftime("%Y-%m-%d %H:%M"),
                    "noise",
                    "Gusto Personal",
                    "Sensibilidad de precio frente a sitios de descuento; la atención fue calificada como amable.",
                    "",
                    "Gracias por visitarnos, Mateo, y por destacar la amabilidad de nuestro equipo. Trabajamos con insumos médicos certificados y especialistas para garantizar resultados seguros. ¡Pregunta por nuestros paquetes cuando gustes!",
                    "posted",
                ),
                (
                    "Valentina C.",
                    5,
                    "Súper puntuales, consultorios impecables y al día siguiente me escribieron para saber cómo seguía. ¡Vale cada peso!",
                    (now - timedelta(days=6, hours=1)).strftime("%Y-%m-%d %H:%M"),
                    "praise",
                    "Elogio del Servicio",
                    "Reseña positiva de 5 estrellas — lista para publicar en redes sociales.",
                    "",
                    "Valentina, ¡mil gracias por un comentario tan especial! Nuestro equipo cuida cada detalle de puntualidad, higiene y seguimiento. ¡Un abrazo!",
                    "posted",
                ),
            ]
            conn.executemany(
                """
                INSERT INTO reviews (author, rating, content, created_at, category, issue_area, filter_reason, suggested_fix, ai_reply, reply_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                seed_reviews,
            )


def get_settings() -> dict:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
        data = dict(row)
        data["auto_reply"] = bool(data["auto_reply"])
        key = data.get("gemini_api_key", "")
        data["has_gemini_key"] = bool(key.strip())
        data["gemini_api_key_masked"] = (
            f"{key[:6]}...{key[-4:]}" if len(key) > 10 else ("***" if key else "")
        )
        data.pop("gemini_api_key", None)
        return data


def get_raw_gemini_key() -> str:
    with get_conn() as conn:
        row = conn.execute("SELECT gemini_api_key FROM settings WHERE id = 1").fetchone()
        return row["gemini_api_key"] if row else ""


def update_settings(payload: dict) -> dict:
    with get_conn() as conn:
        current = dict(conn.execute("SELECT * FROM settings WHERE id = 1").fetchone())
        clinic_name = payload.get("clinic_name", current["clinic_name"]).strip() or current["clinic_name"]
        clinic_handle = payload.get("clinic_handle", current["clinic_handle"]).strip() or current["clinic_handle"]
        tone = payload.get("tone", current["tone"]).strip() or current["tone"]
        brand_color = payload.get("brand_color", current["brand_color"]).strip() or current["brand_color"]
        review_url = payload.get("review_url", current["review_url"]).strip() or current["review_url"]
        auto_reply = 1 if payload.get("auto_reply", bool(current["auto_reply"])) else 0
        gemini_api_key = current["gemini_api_key"]
        if "gemini_api_key" in payload and payload["gemini_api_key"] is not None:
            new_key = payload["gemini_api_key"].strip()
            if new_key == "__CLEAR__":
                gemini_api_key = ""
            elif new_key:
                gemini_api_key = new_key

        conn.execute(
            """
            UPDATE settings
            SET clinic_name = ?, clinic_handle = ?, tone = ?, brand_color = ?,
                review_url = ?, auto_reply = ?, gemini_api_key = ?
            WHERE id = 1
            """,
            (clinic_name, clinic_handle, tone, brand_color, review_url, auto_reply, gemini_api_key),
        )
    return get_settings()


def list_reviews() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM reviews ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def insert_review(record: dict) -> dict:
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO reviews (author, rating, content, created_at, category, issue_area, filter_reason, suggested_fix, ai_reply, reply_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["author"],
                int(record["rating"]),
                record["content"],
                record["created_at"],
                record["category"],
                record["issue_area"],
                record["filter_reason"],
                record["suggested_fix"],
                record["ai_reply"],
                record["reply_status"],
            ),
        )
        row = conn.execute("SELECT * FROM reviews WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def update_review_reply(review_id: int, ai_reply: str, reply_status: str | None = None) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone()
        if not row:
            return None
        status = reply_status or row["reply_status"]
        conn.execute(
            "UPDATE reviews SET ai_reply = ?, reply_status = ? WHERE id = ?",
            (ai_reply, status, review_id),
        )
        updated = conn.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone()
        return dict(updated)


def get_weekly_overview() -> dict:
    reviews = list_reviews()
    total = len(reviews)
    avg_rating = round(sum(r["rating"] for r in reviews) / total, 2) if total else 0.0
    posted_count = sum(1 for r in reviews if r["reply_status"] == "posted")
    actionable = [r for r in reviews if r["category"] == "actionable"]
    noise = [r for r in reviews if r["category"] == "noise"]
    praise = [r for r in reviews if r["category"] == "praise"]

    grouped: dict[str, dict] = {}
    for item in actionable:
        area = item["issue_area"]
        if area not in grouped:
            grouped[area] = {
                "issue_area": area,
                "count": 0,
                "suggested_fix": item["suggested_fix"],
                "examples": [],
            }
        grouped[area]["count"] += 1
        grouped[area]["examples"].append({"id": item["id"], "author": item["author"], "reason": item["filter_reason"]})

    non_praise = len(actionable) + len(noise)
    noise_filtered_pct = round((len(noise) / non_praise) * 100) if non_praise else 0

    return {
        "total_reviews": total,
        "avg_rating": avg_rating,
        "response_rate_pct": round((posted_count / total) * 100) if total else 0,
        "actionable_count": len(actionable),
        "noise_count": len(noise),
        "praise_count": len(praise),
        "noise_filtered_pct": noise_filtered_pct,
        "improvements": list(grouped.values()),
        "filtered_noise": [
            {"id": n["id"], "author": n["author"], "rating": n["rating"], "content": n["content"], "filter_reason": n["filter_reason"]}
            for n in noise
        ],
    }
