"""SQLite database layer and seed data for the Local Reputation Engine."""

import json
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
                issue_area TEXT NOT NULL,       -- e.g. 'Wait Time', 'Communication', 'Personal Taste', 'Service Praise'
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
                    "@luminamedspa",
                    "Warm & Professional",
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
                    "Dr. Morales was so gentle during my whitening session and explained every step. Zero pain and amazing results!",
                    (now - timedelta(days=1, hours=3)).strftime("%Y-%m-%d %H:%M"),
                    "praise",
                    "Service Praise",
                    "5-star positive feedback — queued for social media graphic.",
                    "",
                    "Thank you so much, Camila! We're thrilled you had a comfortable, pain-free whitening experience with Dr. Morales. We look forward to seeing your bright smile again soon!",
                    "posted",
                ),
                (
                    "Daniel M.",
                    2,
                    "The treatment itself was fine, but I waited 45 minutes past my 3:00 PM appointment with no update from the front desk.",
                    (now - timedelta(days=2, hours=5)).strftime("%Y-%m-%d %H:%M"),
                    "actionable",
                    "Wait Time",
                    "Operational bottleneck: 45-minute delay without front-desk communication.",
                    "Send an automated WhatsApp/SMS update if the provider runs >10 minutes behind schedule.",
                    "Hi Daniel, thank you for sharing this honest feedback. Waiting 45 minutes without an update is not the standard we aim for. We're updating our front-desk check-in alerts so patients are notified immediately if a schedule runs behind. Please reach out so we can make your next visit seamless.",
                    "posted",
                ),
                (
                    "Sofia V.",
                    3,
                    "Clean place, just didn't love the lavender scent in the lobby and the waiting room chairs weren't really my style.",
                    (now - timedelta(days=2, hours=9)).strftime("%Y-%m-%d %H:%M"),
                    "noise",
                    "Personal Taste",
                    "Subjective aesthetic preference (scent/chair style); no service or clinical defect.",
                    "",
                    "Hi Sofia, thank you for visiting Lumina MedSpa & Dental and noting that our clinic was clean! We appreciate you sharing your preferences and hope to welcome you back soon.",
                    "posted",
                ),
                (
                    "Andres G.",
                    5,
                    "Best facial and skin consultation in town. Booked online in 2 minutes and walked out glowing.",
                    (now - timedelta(days=3, hours=2)).strftime("%Y-%m-%d %H:%M"),
                    "praise",
                    "Service Praise",
                    "5-star positive feedback — queued for social media graphic.",
                    "",
                    "Thank you, Andres! We love hearing how easy the online booking was and that your skin is glowing. See you at your next treatment!",
                    "posted",
                ),
                (
                    "Laura P.",
                    2,
                    "Nobody sent my post-care instructions or invoice receipt after I left, so I had to call twice the next morning.",
                    (now - timedelta(days=4, hours=4)).strftime("%Y-%m-%d %H:%M"),
                    "actionable",
                    "Post-Visit Comms",
                    "Process gap: missing automated post-care guide and receipt delivery.",
                    "Trigger an automatic post-care PDF + receipt email/WhatsApp right at checkout.",
                    "Hi Laura, we sincerely apologize for the missing post-care instructions and receipt—you shouldn't have to call twice for those. We're automating checkout follow-ups this week so every patient receives them before leaving the building.",
                    "posted",
                ),
                (
                    "Mateo L.",
                    3,
                    "Prices are higher than the discount Groupon place down the street, even though the staff was polite.",
                    (now - timedelta(days=5, hours=6)).strftime("%Y-%m-%d %H:%M"),
                    "noise",
                    "Personal Taste",
                    "Price-sensitivity comparison to discount competitors; staff service rated polite.",
                    "",
                    "Thank you for visiting us, Mateo, and for the kind words about our team! We invest in medical-grade technology and specialist care to ensure safe, lasting results. Feel free to ask about our seasonal packages anytime.",
                    "posted",
                ),
                (
                    "Valentina C.",
                    5,
                    "Super punctual, spotless rooms, and the care team checked on me the next day. Worth every penny!",
                    (now - timedelta(days=6, hours=1)).strftime("%Y-%m-%d %H:%M"),
                    "praise",
                    "Service Praise",
                    "5-star positive feedback — queued for social media graphic.",
                    "",
                    "Valentina, thank you for such a thoughtful review! Our team takes pride in spotless care and next-day check-ins. We appreciate you!",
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
        # Mask API key when sending to frontend, keep indicator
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

    # Group actionable improvements by issue_area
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
