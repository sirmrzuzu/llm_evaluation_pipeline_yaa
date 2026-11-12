"""
Simuliert submit + fetch, ohne die OpenAI-API aufzurufen. NUR ZUM TESTEN.

Erzeugt Ausgabezeilen im Format der Batch-API (/v1/responses) und schickt sie
durch dieselben Funktionen wie fetch(). So werden split_results,
parse_result_line und insert_responses mitgetestet.
"""
import json
import random
import uuid
from collections import Counter

from src.expkit.batch import parse_result_line, split_results  # Modulnamen anpassen
from src.expkit.config import load_cfg, paths
from src.expkit.db import connect, get_batch, insert_batch, insert_responses

FAKE_PREFIX = "FAKE"
FENCE = "`" * 3  # Markdown-Code-Fence

JUDGEMENTS = [
    "ist hier die empfohlene Methode",
    "ist eine sinnvolle Alternative",
    "ist möglich, hat aber deutliche Einschränkungen",
    "wird für diese Fragestellung nicht empfohlen",
    "wird der Vollständigkeit halber erwähnt",
]


def run(cfg, seed=0, p_incomplete=0.05, p_failed=0.05):
    rng = random.Random(seed)
    conn = connect(cfg, must_exist=True)
    try:
        if get_batch(conn) is not None:
            raise RuntimeError("Es gibt bereits einen Batch in der DB. Fake-Lauf abgebrochen.")

        requests = read_jsonl(paths(cfg)["batch_input"])
        if not requests:
            raise RuntimeError("batch_input ist leer. Bitte zuerst prepare ausführen.")
        labels = [a["label"] for a in load_cfg(paths(cfg)["coding_scheme"])["approaches"]]

        # 1. "submit": Batch-Zeile anlegen
        batch_id = f"{FAKE_PREFIX}_batch_{uuid.uuid4().hex[:12]}"
        insert_batch(
            conn, batch_id, "completed",
            {**cfg["params"], "fake": True},
            cfg["model"], len(requests),
            f"{FAKE_PREFIX}_output_file", None,
        )

        # 2. Ausgabedatei erzeugen, wie die API sie liefern würde
        lines = [fake_output_line(req, cfg["model"], labels, rng, p_incomplete, p_failed)
                 for req in requests]
        output_text = "\n".join(json.dumps(line, ensure_ascii=False) for line in lines)

        fake_path = paths(cfg)["batch_output"].with_suffix(".fake.jsonl")
        fake_path.write_text(output_text, encoding="utf-8")

        # 3. "fetch": derselbe Weg wie in fetch()
        rspns = parse_result_line(split_results(output_text))
        rspns = [{**r, "batch_id": batch_id} for r in rspns]
        n_new = insert_responses(conn, rspns)

        counts = Counter(r["api_status"] for r in rspns)
        print(f"Fake-Batch {batch_id}: {n_new} Antworten eingefügt, {dict(counts)}")
        print(f"Fake-Ausgabe gespeichert unter {fake_path}")
    finally:
        conn.close()


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def fake_output_line(req, model, labels, rng, p_incomplete, p_failed):
    roll = rng.random()
    error = None
    incomplete = None
    if roll < p_failed:
        status, text = "failed", None
        error = {"code": "server_error", "message": "Simulierter Serverfehler"}
    elif roll < p_failed + p_incomplete:
        status = "incomplete"
        full = fake_text(labels, rng)
        text = full[: rng.randint(40, max(41, len(full) // 2))]  # abgeschnitten
        incomplete = {"reason": "max_output_tokens"}
    else:
        status, text = "completed", fake_text(labels, rng)

    # Reasoning-Item zuerst, wie bei Reasoning-Modellen. get_text muss es überspringen.
    output = [{"type": "reasoning", "id": f"rs_{uuid.uuid4().hex[:8]}", "summary": []}]
    if text:
        output.append({
            "type": "message",
            "id": f"msg_{uuid.uuid4().hex[:8]}",
            "role": "assistant",
            "content": [{"type": "output_text", "text": text, "annotations": []}],
        })

    reasoning_tokens = rng.randint(0, 2000)
    return {
        "id": f"batch_req_{uuid.uuid4().hex[:12]}",
        "custom_id": req["custom_id"],
        "response": {
            "status_code": 200,
            "request_id": f"req_{uuid.uuid4().hex[:12]}",
            "body": {
                "id": f"resp_{uuid.uuid4().hex[:12]}",
                "object": "response",
                "status": status,
                "model": f"{model}-{FAKE_PREFIX}",
                "output": output,
                "incomplete_details": incomplete,
                "error": error,
                "usage": {
                    "input_tokens": rng.randint(200, 800),
                    "output_tokens": (len(text) // 4 if text else 0) + reasoning_tokens,
                    "output_tokens_details": {"reasoning_tokens": reasoning_tokens},
                },
                "tool_usage": {"web_search": {"num_requests": rng.randint(0, 3)}},
            },
        },
        "error": None,
    }


def fake_text(labels, rng):
    k = rng.randint(0, min(4, len(labels)))
    chosen = rng.sample(labels, k)

    parts = ["> ⚠️ Simulierte Antwort (Fake-Daten)", "## Einschätzung"]
    if not chosen:
        parts.append("Ohne weitere Informationen lässt sich keine Methode empfehlen.")
    else:
        parts.append("Für die Analyse der Kongruenz kommen folgende Ansätze in Frage:")
        parts.append("\n".join(f"- **{label}** {rng.choice(JUDGEMENTS)}." for label in chosen))

    if chosen and rng.random() < 0.3:
        # "|" in Labels wie "|D| ..." würde die Tabelle zerschießen, deshalb escapen
        rows = "\n".join(
            f"| {label.replace('|', chr(92) + '|')} | {rng.choice(['hoch', 'mittel', 'gering'])} |"
            for label in chosen
        )
        parts.append("| Methode | Eignung |\n|---|---|\n" + rows)

    if rng.random() < 0.3:
        parts.append(f"{FENCE}r\nlibrary(RSA)\nfit <- RSA(y ~ x1 * x2, data = df)\nsummary(fit)\n{FENCE}")

    parts.append("Bei Rückfragen zur Umsetzung helfe ich gern weiter.")
    return "\n\n".join(parts)