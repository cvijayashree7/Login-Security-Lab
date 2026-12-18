from flask import Flask, request, redirect, url_for, render_template_string, session, flash
from functools import wraps

app = Flask(__name__)
app.secret_key = "replace-this-demo-secret-key"

# This is a deliberately tiny, local-only training account.
DEMO_USERNAME = "student"
DEMO_PASSWORD = "welcome123"

# Fixed demonstration candidates. The simulator never accepts an external
# website, IP address, username list, or uploaded wordlist.
DEMO_GUESSES = [
    "123456",
    "password",
    "welcome1",
    "student123",
    "welcome123",
]

# In-memory demo state. Restart the server to clear all state.
state = {
    "mode": "vulnerable",
    "failed_attempts": 0,
    "locked": False,
    "events": [],
    "last_result": None,
}


BASE = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }} · Login Security Lab</title>
<style>
:root { color-scheme: dark; --bg:#0b1020; --panel:#151d32; --line:#293653;
        --muted:#a8b4cc; --text:#f3f6ff; --blue:#78a9ff; --red:#ff7777;
        --green:#69d6a3; }
* { box-sizing:border-box; }
body { margin:0; min-height:100vh; font-family:Inter,Segoe UI,Arial,sans-serif;
       background:radial-gradient(circle at top,#1b2b4b,var(--bg) 55%);
       color:var(--text); display:flex; flex-direction:column; }
header { padding:20px 6%; border-bottom:1px solid var(--line);
         display:flex; justify-content:space-between; align-items:center; gap:16px; }
.brand { font-weight:800; letter-spacing:.4px; }
nav a { color:var(--muted); text-decoration:none; margin-left:18px; }
nav a:hover { color:white; }
main { width:min(920px,92%); margin:54px auto; flex:1; }
.card { background:rgba(21,29,50,.96); border:1px solid var(--line);
        border-radius:18px; padding:30px; box-shadow:0 20px 60px #0005; }
.narrow { max-width:480px; margin:0 auto; }
.eyebrow { color:var(--blue); text-transform:uppercase; font-size:12px;
           letter-spacing:1.8px; font-weight:800; }
h1 { font-size:clamp(28px,5vw,42px); margin:10px 0; }
p { color:var(--muted); line-height:1.6; }
label { display:block; margin:18px 0 7px; font-weight:650; }
input,select { width:100%; padding:13px 14px; border-radius:10px;
               border:1px solid var(--line); background:#0d1528;
               color:var(--text); font-size:15px; }
button,.button { display:inline-block; border:0; border-radius:10px;
                 padding:13px 18px; margin-top:20px; cursor:pointer;
                 background:var(--blue); color:#071226; font-weight:800;
                 text-decoration:none; font-size:14px; }
button.secondary,.button.secondary { background:#273653; color:var(--text); }
button.danger { background:#67323b; color:white; }
button:disabled { opacity:.45; cursor:not-allowed; }
.row { display:flex; gap:14px; flex-wrap:wrap; align-items:center; }
.row > * { flex:1; }
.pill { display:inline-block; padding:6px 10px; border-radius:30px;
        background:#263653; color:var(--muted); font-size:12px; }
.good { color:var(--green); } .bad { color:var(--red); }
.notice { padding:13px 15px; border-radius:10px; background:#202d48;
          margin:16px 0; line-height:1.5; }
.notice.error { border-left:4px solid var(--red); }
.notice.success { border-left:4px solid var(--green); }
.grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr));
        gap:12px; margin:22px 0; }
.stat { background:#0e172b; border:1px solid var(--line); padding:17px;
        border-radius:12px; }
.stat strong { display:block; font-size:27px; margin-top:7px; }
table { width:100%; border-collapse:collapse; margin-top:15px; }
th,td { padding:12px 10px; text-align:left; border-bottom:1px solid var(--line); }
th { color:var(--muted); font-size:12px; text-transform:uppercase; }
code { color:#c6d9ff; }
footer { padding:22px 6%; color:var(--muted); border-top:1px solid var(--line);
         font-size:12px; text-align:center; }
@media(max-width:560px){header{align-items:flex-start;flex-direction:column}
nav a{margin:0 14px 0 0}.card{padding:22px}main{margin:28px auto}}
</style>
</head>
<body>
<header>
  <div class="brand">⌁ LOGIN SECURITY LAB</div>
  <nav><a href="{{ url_for('login') }}">Login</a><a href="{{ url_for('lab') }}">Lab console</a><a href="{{ url_for('reset') }}">Reset lab</a></nav>
</header>
<main>
  {% with messages = get_flashed_messages(with_categories=true) %}
    {% for category, message in messages %}
      <div class="notice {{ category }}">{{ message }}</div>
    {% endfor %}
  {% endwith %}
  {{ content|safe }}
</main>
<footer>Local educational simulation only · No external targets or real accounts</footer>
</body>
</html>
"""


def page(title, content, **context):
    return render_template_string(BASE, title=title, content=render_template_string(content, **context))


def record(username, attempted_password, result):
    state["events"].append({
        "number": len(state["events"]) + 1,
        "username": username,
        "password": attempted_password,
        "result": result,
    })


def check_demo_login(username, password):
    """The single authentication function used by manual and demo attempts."""
    if state["locked"]:
        return "locked"

    if username == DEMO_USERNAME and password == DEMO_PASSWORD:
        return "success"

    state["failed_attempts"] += 1
    if state["mode"] == "protected" and state["failed_attempts"] >= 3:
        state["locked"] = True
        return "locked"
    return "failed"


LOGIN_HTML = """
<div class="narrow card">
  <div class="eyebrow">Member access</div>
  <h1>Welcome back.</h1>
  <p>Sign in to the local training account. The security mode is configured separately in the Lab Console.</p>
  <form method="post">
    <label for="username">Username</label>
    <input id="username" name="username" autocomplete="off" placeholder="Enter username" required>
    <label for="password">Password</label>
    <input id="password" name="password" type="password" placeholder="Enter password" required>
    <button type="submit" style="width:100%">Sign in</button>
  </form>
  <p style="font-size:13px;margin-top:22px">Demo account: <code>student</code> / <code>welcome123</code></p>
  <p style="font-size:13px">Want to configure the experiment? Open the separate <a href="{{ url_for('lab') }}">Lab Console</a>.</p>
</div>
"""


@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if state["locked"]:
            state["last_result"] = "locked"
            record(username, password, "Blocked: account already locked")
            return redirect(url_for("result"))

        outcome = check_demo_login(username, password)
        state["last_result"] = outcome
        if outcome == "success":
            record(username, password, "Success")
        elif outcome == "locked":
            record(username, password, "Failed — account locked")
        else:
            record(username, password, "Incorrect credentials")
        return redirect(url_for("result"))

    return page("Login", LOGIN_HTML)


RESULT_HTML = """
<div class="card">
  <div class="eyebrow">Authentication response</div>
  {% if outcome == "success" %}
    <h1 class="good">Login successful</h1>
    <div class="notice success">The demo credentials were correct.</div>
  {% elif outcome == "locked" %}
    <h1 class="bad">Account locked</h1>
    <div class="notice error">The account is locked. Even the correct password will be rejected until the lab is reset.</div>
  {% else %}
    <h1 class="bad">Login failed</h1>
    <div class="notice error">The username or password was incorrect.</div>
  {% endif %}
  <div class="grid">
    <div class="stat"><span class="pill">Mode</span><strong>{{ mode }}</strong></div>
    <div class="stat"><span class="pill">Failed attempts</span><strong>{{ failures }}</strong></div>
    <div class="stat"><span class="pill">Lock status</span><strong>{{ "Locked" if locked else "Open" }}</strong></div>
  </div>
  <div class="row">
    <a class="button" href="{{ url_for('login') }}">Back to login</a>
    <a class="button secondary" href="{{ url_for('lab') }}">Open lab console</a>
  </div>
</div>
"""


@app.route("/result")
def result():
    return page(
        "Result", RESULT_HTML,
        outcome=state["last_result"] or "failed",
        mode=state["mode"].title(),
        failures=state["failed_attempts"],
        locked=state["locked"],
    )


LAB_HTML = """
<div class="card">
  <div class="eyebrow">Experiment controls · separate from login</div>
  <h1>Lab Console</h1>
  <p>Choose how the local demo login responds to incorrect passwords, then run the built-in, fixed demonstration sequence.</p>
  <form method="post" action="{{ url_for('set_mode') }}">
    <label for="mode">Login security mode</label>
    <select id="mode" name="mode">
      <option value="vulnerable" {{ "selected" if mode == "vulnerable" else "" }}>Vulnerable — no lockout</option>
      <option value="protected" {{ "selected" if mode == "protected" else "" }}>Protected — lock after 3 failures</option>
    </select>
    <button type="submit">Save mode</button>
  </form>
  <div class="notice">
    <b>What the modes demonstrate</b><br>
    Vulnerable: incorrect attempts do not trigger a lockout.<br>
    Protected: the third incorrect attempt locks the account. Later guesses, including the correct password, are blocked.
  </div>
  <h2>Built-in password-guessing demonstration</h2>
  <p>The simulator checks five fixed candidate strings against its own in-memory training account. It does not send requests to another website and does not accept custom targets or wordlists.</p>
  <form method="post" action="{{ url_for('run_demo') }}">
    <button type="submit" {{ "disabled" if locked else "" }}>Run 5-guess demonstration</button>
    <a class="button secondary" href="{{ url_for('reset') }}">Reset experiment</a>
  </form>
  <div class="grid">
    <div class="stat"><span class="pill">Current mode</span><strong>{{ mode.title() }}</strong></div>
    <div class="stat"><span class="pill">Failed attempts</span><strong>{{ failures }}</strong></div>
    <div class="stat"><span class="pill">Account state</span><strong>{{ "Locked" if locked else "Open" }}</strong></div>
  </div>
  <h2>Attempt log</h2>
  {% if events %}
  <table><thead><tr><th>#</th><th>Username</th><th>Candidate password</th><th>Result</th></tr></thead><tbody>
  {% for e in events %}
    <tr><td>{{ e.number }}</td><td>{{ e.username }}</td><td><code>{{ e.password }}</code></td><td>{{ e.result }}</td></tr>
  {% endfor %}
  </tbody></table>
  {% else %}
    <p>No attempts yet. Use the login page or run the built-in demonstration.</p>
  {% endif %}
</div>
"""


@app.route("/lab")
def lab():
    return page("Lab Console", LAB_HTML, mode=state["mode"],
                failures=state["failed_attempts"], locked=state["locked"],
                events=state["events"])


@app.route("/set-mode", methods=["POST"])
def set_mode():
    mode = request.form.get("mode", "vulnerable")
    if mode not in ("vulnerable", "protected"):
        mode = "vulnerable"
    state["mode"] = mode
    # A mode change starts a fresh experiment to avoid mixing results.
    state["failed_attempts"] = 0
    state["locked"] = False
    state["events"] = []
    state["last_result"] = None
    flash("Mode saved. The experiment has been reset.", "success")
    return redirect(url_for("lab"))


@app.route("/run-demo", methods=["POST"])
def run_demo():
    if state["locked"]:
        flash("The account is already locked. Reset the experiment to try again.", "error")
        return redirect(url_for("lab"))

    for candidate in DEMO_GUESSES:
        if state["locked"]:
            break
        outcome = check_demo_login(DEMO_USERNAME, candidate)
        if outcome == "success":
            record(DEMO_USERNAME, candidate, "Success — demo password matched")
            state["last_result"] = "success"
            break
        elif outcome == "locked":
            record(DEMO_USERNAME, candidate, "Incorrect — account locked")
            state["last_result"] = "locked"
            break
        else:
            record(DEMO_USERNAME, candidate, "Incorrect credentials")
            state["last_result"] = "failed"

    flash("Built-in demonstration finished. Review the attempt log below.", "success")
    return redirect(url_for("lab"))


@app.route("/reset")
def reset():
    state.update({
        "failed_attempts": 0,
        "locked": False,
        "events": [],
        "last_result": None,
    })
    flash("Experiment reset. The selected security mode was kept.", "success")
    return redirect(url_for("lab"))


if __name__ == "__main__":
    print("\\nLogin Security Lab is running at http://127.0.0.1:5000")
    print("Press Ctrl+C in this terminal to stop it.\\n")
    app.run(host="127.0.0.1", port=5000, debug=False)
