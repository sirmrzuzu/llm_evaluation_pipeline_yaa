from datetime import datetime, timezone
import json
import sqlite3

from src.expkit.config import paths


def connect(cfg, must_exist=False):
    path_db = paths(cfg)["db"]
    if must_exist and not path_db.exists():
        raise FileNotFoundError(f"{path_db} does not exist. Please execute prepare first.")
    conn = sqlite3.connect(paths(cfg)["db"])
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_schema(conn):
    with conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS requests
                        (
                        custom_id   TEXT PRIMARY KEY,
                        blind_id   INTEGER NOT NULL UNIQUE,
                        condition_name  TEXT NOT NULL,
                        prompt_id  TEXT NOT NULL,
                        repetition   INTEGER NOT NULL,
                        prompt_text  TEXT NOT NULL
                        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS batches (
                        batch_id   TEXT PRIMARY KEY,
                        submitted_at  TEXT NOT NULL,
                        status      TEXT NOT NULL CHECK (status IN ('validating', 'failed', 'in_progress', 'finalizing', 'completed', 'expired', 'cancelling', 'cancelled')),
                        model    TEXT NOT NULL,
                        params_json    TEXT NOT NULL,
                        n_requests     INTEGER NOT NULL,
                        output_file_id TEXT,
                        error_file_id TEXT
                    )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS codings (
                        id       INTEGER PRIMARY KEY,
                        custom_id   TEXT REFERENCES requests (custom_id),
                        pass_no INTEGER NOT NULL DEFAULT 1,
                        first_mentioned TEXT,
                        confidence INTEGER,
                        comment TEXT,
                        coded_at   TEXT NOT NULL
                    )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS coding_approaches (
                        approach_id   TEXT NOT NULL,
                        coding_id INTEGER REFERENCES codings(id),
                        other_label TEXT NOT NULL DEFAULT '', 
                        category TEXT NOT NULL CHECK (category IN ('RMA','RSRA','VAMA','NR','ERA')),
                        r_code INTEGER NOT NULL DEFAULT 0,
                        PRIMARY KEY (coding_id, approach_id, other_label)
                    )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS responses (
                        custom_id   TEXT PRIMARY KEY REFERENCES requests (custom_id),
                        batch_id   TEXT NOT NULL REFERENCES batches (batch_id),
                        text    TEXT,
                        api_status TEXT,
                        incomplete_reason  TEXT,
                        tokens_in INTEGER,
                        tokens_out INTEGER,
                        reasoning_tokens INTEGER,
                        num_websearch INTEGER,
                        model_returned TEXT,
                        error_message TEXT,
                        fetched_at  TEXT NOT NULL
                    )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS flags (
                        custom_id  TEXT NOT NULL REFERENCES requests (custom_id),
                        pass_no    INTEGER NOT NULL,
                        flagged_at TEXT NOT NULL,
                        PRIMARY KEY (custom_id, pass_no)
                    )""")

def _fetch_one(conn, sql, params):
    row = conn.execute(sql, params).fetchone()
    if row is None:
        return None
    return dict(row)

def insert_requests(conn, rqsts):
    with conn:
        new_rows = conn.executemany(
            """
            INSERT INTO requests (custom_id, blind_id, condition_name, prompt_id, repetition, prompt_text)
            VALUES (:custom_id, :blind_id, :condition, :prompt_id, :repetition, :prompt_text)""",
            rqsts,
        ).rowcount

    return new_rows

def count_requests(conn):
    n = conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
    return n

def get_request(conn, custom_id):
    return _fetch_one(conn, "SELECT * FROM requests WHERE custom_id = ?", (custom_id,))

def get_all_requests(conn):
    rows = conn.execute("SELECT * FROM requests").fetchall()
    return [dict(r) for r in rows]

def get_request_by_blind_id(conn, blind_id):
    return _fetch_one(conn, "SELECT * FROM requests WHERE blind_id = ?", (blind_id,))

def insert_batch(conn, batch_id, status, params, model, n_requests, output_file_id, error_file_id):
    params_json = json.dumps(params, sort_keys=True)
    submitted_at = datetime.now(timezone.utc).isoformat()
    with conn:
        conn.execute(
            """
            INSERT INTO batches (batch_id, submitted_at, status, params_json, model, n_requests, output_file_id, error_file_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (batch_id, submitted_at, status, params_json, model, n_requests, output_file_id, error_file_id)
        )

def get_batch(conn):
    row = conn.execute("SELECT * FROM batches ORDER BY submitted_at DESC LIMIT 1").fetchone()
    if row is None:
        return None
    return dict(row)

def update_batch(conn, batch_id, status, output_file_id, error_file_id):
    with conn:
        n = conn.execute(
            """
            UPDATE batches
            SET status = ?, output_file_id = ?, error_file_id = ?
            WHERE batch_id = ?""",
            (status, output_file_id, error_file_id, batch_id)
        ).rowcount
        if n == 0:
            raise ValueError(f"{batch_id} was not found!")

def insert_responses(conn, rspns):
    fetched_at = datetime.now(timezone.utc).isoformat()
    rspns = [{**r, "fetched_at": fetched_at} for r in rspns]
    with conn:
        new_rows = conn.executemany(
            """
            INSERT INTO responses (custom_id, batch_id, text, api_status, incomplete_reason, tokens_in, tokens_out, reasoning_tokens, num_websearch, model_returned, error_message, fetched_at)
            VALUES (:custom_id, :batch_id, :text, :api_status, :incomplete_reason, :tokens_in, :tokens_out, :reasoning_tokens, :num_websearch, :model_returned, :error_message, :fetched_at)
            ON CONFLICT(custom_id) DO NOTHING""",
            rspns,
        ).rowcount
    return new_rows

def get_response(conn, custom_id):
    return _fetch_one(conn,"SELECT * FROM responses WHERE custom_id = ?", (custom_id,))

def missing_responses(conn):
    rows = conn.execute(
        """
        SELECT requests.custom_id 
        FROM requests 
        LEFT JOIN responses 
        ON responses.custom_id = requests.custom_id 
        WHERE responses.custom_id IS NULL 
        ORDER BY requests.custom_id"""
    ).fetchall()
    return [r["custom_id"] for r in rows]

def save_coding(conn, custom_id, pass_no, coding, approaches):
    coded_at = datetime.now(timezone.utc).isoformat()
    with conn:
        cursor = conn.execute(
            """
            INSERT INTO codings (custom_id, pass_no, first_mentioned, confidence, comment, coded_at)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (custom_id, pass_no, coding["first_mentioned"], coding["confidence"], coding["comment"], coded_at),
        )
        coding_id = cursor.lastrowid
        approaches = [{**a, "coding_id": coding_id} for a in approaches]

        conn.executemany(
            """
            INSERT INTO coding_approaches (approach_id, coding_id, other_label, category, r_code)
            VALUES (:approach_id, :coding_id, :other_label, :category, :r_code)""",
            approaches,
        )
    return coding_id

def get_coding(conn, custom_id, pass_no):
    coding = _fetch_one(conn, "SELECT * FROM codings WHERE custom_id = ? AND pass_no = ? ORDER BY id DESC LIMIT 1", (custom_id, pass_no))
    if coding is None:
        return None
    approaches = get_approaches(conn, coding["id"])
    return {**coding, "approaches":approaches}

def get_latest_codings(conn, pass_no):
    """Eine Zeile pro Request mit der neuesten Kodierung (oder None-Feldern)."""
    rows = conn.execute(
        """
            SELECT
            requests.blind_id,
            requests.custom_id,
            requests.condition_name AS condition,
            requests.prompt_id,
            requests.repetition,
            responses.custom_id   AS response_id,
            responses.api_status,
            responses.tokens_in,
            responses.tokens_out,
            responses.reasoning_tokens,
            responses.num_websearch,
            responses.text IS NOT NULL AS has_text,
            codings.id            AS coding_id,
            codings.first_mentioned,
            codings.confidence,
            codings.comment
            FROM requests
            LEFT JOIN responses ON responses.custom_id = requests.custom_id
            LEFT JOIN codings ON codings.id = (
            SELECT MAX(c2.id) FROM codings c2
            WHERE c2.custom_id = requests.custom_id AND c2.pass_no = ?)
            ORDER BY requests.blind_id"""
        , (pass_no,)).fetchall()
    return [dict(r) for r in rows]

def get_approaches(conn, coding_id):
    """Liste der gespeicherten Approaches. None, wenn coding_id None ist (keine Kodierung)."""
    if coding_id is None:
        return None
    rows = conn.execute(
        """
        SELECT approach_id, other_label, category, r_code
        FROM coding_approaches
        WHERE coding_id = ?
        ORDER BY approach_id""",
        (coding_id,)
    ).fetchall()
    return [dict(r) for r in rows]

def set_flag(conn, custom_id, pass_no):
    flagged_at = datetime.now(timezone.utc).isoformat()
    with conn:
        conn.execute(
            """
            INSERT INTO flags (custom_id, pass_no, flagged_at)
            VALUES (?,?,?)
            ON CONFLICT (custom_id, pass_no) DO NOTHING""",(custom_id, pass_no, flagged_at))

def clear_flag(conn, custom_id, pass_no):
    with conn:
        conn.execute(
            "DELETE FROM flags WHERE custom_id = ? AND pass_no = ?",
            (custom_id, pass_no),
        )

def is_flagged(conn, custom_id, pass_no):
    row = conn.execute(
        """
        SELECT 1
        FROM flags
        WHERE custom_id = ? AND pass_no = ?""",
        (custom_id, pass_no)
    ).fetchone()
    return row is not None

def get_flagged(conn, pass_no):
    rows = conn.execute(
        """
        SELECT requests.blind_id, flags.flagged_at, codings.comment, codings.coded_at
        FROM flags
        JOIN requests ON requests.custom_id = flags.custom_id
        LEFT JOIN codings ON codings.id = (
            SELECT MAX(c2.id) FROM codings c2
            WHERE c2.custom_id = flags.custom_id AND c2.pass_no = flags.pass_no
        )
        WHERE flags.pass_no = ?
        ORDER BY flags.flagged_at""",
        (pass_no,),
    ).fetchall()
    return [dict(r) for r in rows]