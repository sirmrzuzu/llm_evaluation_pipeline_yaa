import random

from flask import Flask, g, redirect, request, url_for, render_template, app, current_app, abort, config

from src.expkit.config import load_cfg, paths
from src.expkit.db import connect, get_all_requests, count_requests, get_response, save_coding, get_coding, is_flagged, \
    clear_flag, set_flag, get_flagged
from src.expkit.markdown_render import CODE_CSS, render_markdown, render_markdown_with_math


def create_app(cfg, pass_no):
    app = Flask(__name__)
    app.config["CFG"] = cfg
    app.config["PASS_NO"] = pass_no
    conn_start = connect(cfg, must_exist=True)
    try:
        bc_pairs = blind_custom(conn_start)
        blind_mapping, _ = create_mappings(bc_pairs)
        blind_ids = [bc_pair[0] for bc_pair in bc_pairs]
        order = coding_order(blind_ids, cfg["coding_seed"], pass_no)
        app.config["BLIND_MAPPING"] = blind_mapping
        app.config["ORDER"] = order
    finally:
        conn_start.close()

    coding_scheme = load_cfg(paths(cfg)["coding_scheme"])
    app.config["APPROACHES"] = coding_scheme["approaches"]
    app.config["CATEGORIES"] = coding_scheme["categories"]


    @app.route("/")
    def index():
        conn = get_conn()
        codeable = codeable_ids(conn)
        if not codeable:
            return "No codeables found, did you fetch?"
        coded = coded_ids(conn, pass_no)
        order = current_app.config["ORDER"]
        next_id = next_blind_id(order, codeable, coded)
        if next_id is None:
            return redirect(url_for("done"))
        return redirect(url_for("show_response", blind_id=next_id))

    @app.route("/show_response/<int:blind_id>", methods=["GET", "POST"])
    def show_response(blind_id):
        conn = get_conn()
        b_mapping = current_app.config["BLIND_MAPPING"]
        if blind_id not in b_mapping:
            abort(404)

        if request.method == "POST":
            custom_id = b_mapping[blind_id]
            coding, approaches = parse_form(
                request.form,
                current_app.config["APPROACHES"],
                current_app.config["CATEGORIES"],
            )
            save_coding(conn, custom_id, pass_no, coding, approaches)

            if "flagged" in request.form:
                set_flag(conn, custom_id, pass_no)
            else:
                clear_flag(conn, custom_id, pass_no)

            if request.form.get("return_to") == "flagged":
                return redirect(url_for("flagged_list"))
            return redirect(url_for("index"))

        coding = get_coding(conn, b_mapping[blind_id], pass_no)
        existing_cats, existing_r, existing_other = {}, set(), ""
        if coding is not None:
            existing_cats = {a["approach_id"]: a["category"] for a in coding["approaches"]}
            existing_r = {a["approach_id"] for a in coding["approaches"] if a["r_code"] == 1}
            existing_other = next(
                (a["other_label"] for a in coding["approaches"] if a["other_label"]),
                "",
            )
        text = get_response(conn, b_mapping[blind_id])["text"]
        coded = coded_ids(conn, pass_no)
        prev_id = prev_blind_id(current_app.config["ORDER"], coded, blind_id)
        return render_template("show.html",
                               blind_id=blind_id,
                               pass_no=pass_no,
                               html=render_markdown_with_math(text),
                               raw_text= text,
                               approaches= current_app.config["APPROACHES"],
                               categories= current_app.config["CATEGORIES"],
                               existing = coding,
                               existing_cats= existing_cats,
                               existing_r = existing_r,
                               existing_other = existing_other,
                               prev_id = prev_id,
                               flagged=is_flagged(conn, b_mapping[blind_id], pass_no),
                               return_to=request.args.get("return_to", ""),
        )

    @app.route("/flagged")
    def flagged_list():
        entries = get_flagged(get_conn(), pass_no)
        return render_template("flagged.html", entries=entries, pass_no=pass_no)

    @app.route("/unflag/<int:blind_id>", methods=["POST"])
    def unflag(blind_id):
        b_mapping = current_app.config["BLIND_MAPPING"]
        if blind_id not in b_mapping:
            abort(404)
        clear_flag(get_conn(), b_mapping[blind_id], pass_no)
        return redirect(url_for("flagged_list"))

    @app.route("/done")
    def done():
        return "Done"

    @app.teardown_appcontext
    def teardown_db(exception):
        conn = g.pop('conn', None)
        if conn is not None:
            conn.close()

    @app.context_processor
    def inject_code_css():
        return {"code_css": CODE_CSS}

    return app

def run(cfg, pass_no):
    app = create_app(cfg, pass_no)
    app.run(debug=False, host="127.0.0.1", port=5000)

def get_conn():
    cfg = current_app.config["CFG"]
    if 'conn' not in g:
        g.conn = connect(cfg, must_exist=True)
    return g.conn

def blind_custom(conn):
    all_rqsts = get_all_requests(conn)
    return [(r["blind_id"], r["custom_id"]) for r in all_rqsts]

def create_mappings(b_c_pairs):
    blind_mapping = dict(b_c_pairs)
    custom_mapping = {c:b for (b,c) in b_c_pairs}
    return blind_mapping, custom_mapping

def coding_order(blind_ids, coding_seed, pass_no):
    # sort before shuffle for recreation
    blind_ids = sorted(blind_ids)
    rng = random.Random(coding_seed + pass_no)
    rng.shuffle(blind_ids)
    return blind_ids

def codeable_ids(conn):
    rows = conn.execute("""
    SELECT requests.blind_id
    FROM requests
    JOIN responses ON responses.custom_id = requests.custom_id
    WHERE responses.api_status = 'completed'
    AND responses.text IS NOT NULL""")
    return {r["blind_id"] for r in rows}

def coded_ids(conn, pass_no):
    rows = conn.execute("""
    SELECT DISTINCT requests.blind_id
    FROM codings
    JOIN requests ON requests.custom_id = codings.custom_id
    WHERE codings.pass_no = ?""", (pass_no,))
    return {r["blind_id"] for r in rows}

def next_blind_id(order, codeable, coded):
    for b_id in order:
        if b_id in codeable and b_id not in coded:
            return b_id
    return None

def prev_blind_id(order, coded, current_id):
    prev = None
    for b_id in order:
        if b_id == current_id:
            return prev
        if b_id in coded:
            prev = b_id
    return prev

def parse_form(form, scheme_approaches, categories):
    valid_ids = {a["id"] for a in scheme_approaches}

    first = form.get("first_mentioned") or None
    if first is not None and first not in valid_ids:
        abort(400, "Ungültige first_mentioned")

    confidence = form.get("confidence", type=int)
    if confidence is None or not 0 <= confidence <= 100:
        abort(400, "Ungültige Confidence")

    coding = {
        "first_mentioned": first,
        "confidence": confidence,
        "comment": (form.get("comment") or "").strip() or None,
    }

    approaches = []
    for approach in scheme_approaches:
        a_id = approach["id"]
        category = form.get(f"cat_{a_id}", "")
        if category == "":
            continue
        if category not in categories:
            abort(400, f"Ungültige Kategorie für {a_id}")

        if approach.get("free_text"):
            other_label = (form.get("other_label") or "").strip()
        else:
            other_label = ""

        approaches.append({
            "approach_id": a_id,
            "other_label": other_label,
            "category": category,
            "r_code": 1 if f"r_{a_id}" in form else 0,
        })
    return coding, approaches