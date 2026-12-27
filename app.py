from flask import Flask, request, jsonify, render_template_string, send_from_directory, session, redirect, url_for
from datetime import datetime, timedelta, timezone
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash
from functools import wraps
import json, os, re, secrets, base64, requests, threading, time
from urllib.parse import quote

app = Flask(__name__)
app.secret_key = os.getenv("SESSION_SECRET", "").strip() or secrets.token_hex(32)
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin").strip()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "").strip()
ADMIN_PASSWORD_HASH = os.getenv("ADMIN_PASSWORD_HASH", "").strip()
LICENSES_FILE = "licenses.json"
BUG_LICENSES_FILE = "licensesBug.json"
CALLBOSS_ACCOUNTS_FILE = "accountsCallBoss.json"
CALLBOSS_ONLINE_FILE = "onlineCallBoss.json"
CALLBOSS_NOMAC_ONLINE_FILE = "onlineCallBossNoMac.json"
ROOM_INFO_FILE = "roomInfo.json"
CONFIG_FILE   = "config.json"
PHIENBAN_FILE = "phienban.json"
ONLINE_FILE   = "online.json"
UPLOAD_FOLDER = "uploads"
ALLOWED_EXTENSIONS = {'zip'}
ONLINE_TIMEOUT_SECONDS = 180
ROOM_INFO_TIMEOUT_SECONDS = int(os.getenv('ROOM_INFO_TIMEOUT_SECONDS', '180') or 180)
PAYMENT_ORDERS_FILE = "payment_orders.json"
SEPAY_BANK_CODE = os.getenv("SEPAY_BANK_CODE", "").strip()
SEPAY_ACCOUNT_NO = os.getenv("SEPAY_ACCOUNT_NO", "").strip()
SEPAY_ACCOUNT_NAME = os.getenv("SEPAY_ACCOUNT_NAME", "").strip()
SEPAY_WEBHOOK_API_KEY = os.getenv("SEPAY_WEBHOOK_API_KEY", "").strip()
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
ZALO_BOT_TOKEN = os.getenv("ZALO_BOT_TOKEN", "").strip()
ZALO_CHAT_ID = os.getenv("ZALO_CHAT_ID", "").strip()
SEPAY_QR_TEMPLATE = os.getenv("SEPAY_QR_TEMPLATE", "https://qr.sepay.vn/img?acc={account}&bank={bank}&amount={amount}&des={content}&template=compact").strip()
SEPAY_PACKAGES = {30: 50000, 60: 100000, 90: 150000}
PAYMENT_GATEWAYS = ('sepay',)
SEPAY_FREE_LIMIT = int(os.getenv('SEPAY_FREE_LIMIT', '50') or 50)
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.getenv("GITHUB_REPO", "").strip()
GITHUB_BRANCH = os.getenv("GITHUB_BRANCH", "main").strip()
GITHUB_LICENSES_PATH = os.getenv("GITHUB_LICENSES_PATH", "licenses.json").strip()
GITHUB_ORDERS_PATH = os.getenv("GITHUB_ORDERS_PATH", "payment_orders.json").strip()
GITHUB_DATA_PATHS = {
    "licenses.json": GITHUB_LICENSES_PATH,
    "payment_orders.json": GITHUB_ORDERS_PATH,
    "licensesBug.json": os.getenv("GITHUB_BUG_LICENSES_PATH", "licensesBug.json").strip(),
    "accountsCallBoss.json": os.getenv("GITHUB_CALLBOSS_PATH", "accountsCallBoss.json").strip(),
    "roomInfo.json": os.getenv("GITHUB_ROOM_INFO_PATH", "roomInfo.json").strip(),
    "config.json": os.getenv("GITHUB_CONFIG_PATH", "config.json").strip(),
    "phienban.json": os.getenv("GITHUB_VERSION_PATH", "phienban.json").strip(),
}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def admin_password_valid(password):
    if ADMIN_PASSWORD_HASH:
        try:
            return check_password_hash(ADMIN_PASSWORD_HASH, password)
        except Exception:
            return False
    return bool(ADMIN_PASSWORD) and secrets.compare_digest(password, ADMIN_PASSWORD)

def is_admin_logged_in():
    return session.get("admin_authenticated") is True

@app.route('/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = str(request.form.get('username') or '').strip()
        password = str(request.form.get('password') or '')
        if secrets.compare_digest(username, ADMIN_USERNAME) and admin_password_valid(password):
            session.clear()
            session['admin_authenticated'] = True
            session['admin_username'] = username
            return redirect(url_for('home'))
        return render_template_string(ADMIN_LOGIN_HTML, error='Sai tài khoản hoặc mật khẩu'), 401
    if is_admin_logged_in():
        return redirect(url_for('home'))
    return render_template_string(ADMIN_LOGIN_HTML, error='')

@app.route('/logout', methods=['GET', 'POST'])
def admin_logout():
    session.clear()
    return redirect(url_for('admin_login'))

@app.before_request
def require_admin_for_dashboard():
    path = request.path
    protected = (
        path == '/' or
        path in {'/config', '/licenses', '/payment-orders', '/bug-licenses',
                 '/callboss-accounts', '/online', '/files', '/payment-config'} or
        path.startswith('/licenses/') or
        path.startswith('/payment-orders/') or
        path.startswith('/bug-licenses/') or
        path.startswith('/callboss-accounts/') or
        (path == '/room-info' and request.method == 'GET') or
        (path == '/files/upload') or
        (path.startswith('/files/') and path != '/files/' and request.method == 'DELETE') or
        (path == '/version' and request.method == 'POST')
    )
    if not protected or is_admin_logged_in():
        return None
    if path == '/':
        return redirect(url_for('admin_login'))
    return jsonify({'error': 'admin_login_required'}), 401

ADMIN_LOGIN_HTML = r'''<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<meta name="color-scheme" content="dark">
<title>Đăng nhập · TNDragon Tool</title>
<link rel="icon" href="/favicon.ico" type="image/x-icon">
{{ pwa_head|safe }}
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&family=Roboto+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>
:root{--orange:#ff8a1f;--orange2:#e8740a;--cyan:#38d5f5;--red:#f87171;--text:#f1f5fb;--sub:#9aa7bd;
  --line:rgba(255,255,255,.10);--line-strong:rgba(255,255,255,.18);--ring:0 0 0 3px rgba(255,138,31,.25)}
*{box-sizing:border-box;margin:0;padding:0}
html,body{min-height:100%}
body{min-height:100vh;display:grid;place-items:center;padding:24px;position:relative;overflow:hidden;
  background:linear-gradient(rgba(6,8,14,.82),rgba(6,8,14,.92)),url('/backgroup.jpg') center/cover no-repeat fixed,#0a0d14;
  color:var(--text);font-family:'Be Vietnam Pro',system-ui,-apple-system,'Segoe UI',sans-serif;-webkit-font-smoothing:antialiased}
body::before,body::after{content:'';position:fixed;width:520px;height:520px;border-radius:50%;filter:blur(110px);opacity:.22;pointer-events:none;z-index:0}
body::before{top:-180px;left:-160px;background:var(--orange)}
body::after{bottom:-200px;right:-160px;background:var(--cyan)}
.shell{position:relative;z-index:1;width:min(420px,100%);animation:rise .5s cubic-bezier(.2,.8,.2,1) both}
@keyframes rise{from{opacity:0;transform:translateY(14px) scale(.985)}to{opacity:1;transform:none}}
.brand{display:flex;flex-direction:column;align-items:center;margin-bottom:22px;text-align:center}
.mark{width:56px;height:56px;border-radius:16px;display:grid;place-items:center;margin-bottom:14px;
  background:linear-gradient(135deg,var(--orange),#ff5e62);box-shadow:0 12px 30px -8px rgba(255,138,31,.7),inset 0 1px 0 rgba(255,255,255,.35)}
.mark svg{width:28px;height:28px;color:#1a0e00}
.brand h1{font-family:'Roboto Mono',monospace;font-size:22px;font-weight:700;letter-spacing:1.5px}
.brand p{margin-top:6px;color:var(--sub);font-size:13px}
.box{position:relative;padding:30px 28px 26px;border-radius:20px;border:1px solid var(--line);
  background:linear-gradient(180deg,rgba(23,29,43,.86),rgba(15,19,29,.90));
  backdrop-filter:blur(18px) saturate(140%);-webkit-backdrop-filter:blur(18px) saturate(140%);
  box-shadow:0 30px 70px -24px rgba(0,0,0,.85),0 2px 8px rgba(0,0,0,.3)}
.box::before{content:'';position:absolute;top:0;left:24px;right:24px;height:2px;border-radius:2px;
  background:linear-gradient(90deg,var(--orange),#ff5e62 50%,var(--cyan))}
.box h2{font-size:17px;font-weight:700;margin-bottom:4px}
.box .hint{font-size:13px;color:var(--sub);margin-bottom:22px}
.field{margin-bottom:16px}
.field label{display:block;font-size:11px;font-weight:600;letter-spacing:1px;text-transform:uppercase;color:var(--sub);margin-bottom:7px}
.control{position:relative}
.control .ico{position:absolute;left:14px;top:50%;transform:translateY(-50%);width:18px;height:18px;color:var(--sub);pointer-events:none;transition:color .15s}
.control input{width:100%;height:46px;padding:0 44px 0 42px;border-radius:11px;border:1px solid var(--line-strong);
  background:rgba(8,11,18,.65);color:var(--text);font-family:inherit;font-size:14px;outline:none;transition:border-color .15s,box-shadow .15s,background .15s}
.control input::placeholder{color:rgba(154,167,189,.5)}
.control input:hover{border-color:rgba(255,255,255,.28)}
.control input:focus{border-color:var(--orange);box-shadow:var(--ring);background:rgba(8,11,18,.85)}
.control:focus-within .ico{color:var(--orange)}
.eye{position:absolute;right:6px;top:50%;transform:translateY(-50%);width:34px;height:34px;display:grid;place-items:center;
  border:0;border-radius:8px;background:transparent;color:var(--sub);cursor:pointer;transition:color .15s,background .15s}
.eye:hover{color:var(--text);background:rgba(255,255,255,.07)}
.eye:focus-visible{outline:none;box-shadow:var(--ring)}
.eye svg{width:18px;height:18px}
.eye .off{display:none}
.eye.on .off{display:block}.eye.on .show{display:none}
.caps{display:none;margin-top:7px;font-size:12px;color:#fbbf24}
.caps.visible{display:block}
.error{display:flex;align-items:center;gap:9px;margin-bottom:16px;padding:11px 13px;border-radius:11px;font-size:13px;
  color:#fecaca;background:rgba(248,113,113,.10);border:1px solid rgba(248,113,113,.35);animation:shake .4s}
.error svg{flex:0 0 auto;width:18px;height:18px;color:var(--red)}
@keyframes shake{20%,60%{transform:translateX(-5px)}40%,80%{transform:translateX(5px)}}
.submit{position:relative;width:100%;height:48px;margin-top:6px;border:0;border-radius:11px;cursor:pointer;
  font-family:inherit;font-size:14px;font-weight:700;letter-spacing:.8px;color:#1a0e00;
  background:linear-gradient(135deg,var(--orange),var(--orange2));box-shadow:0 12px 26px -10px rgba(255,138,31,.8);
  transition:filter .15s,transform .15s,box-shadow .15s}
.submit:hover{filter:brightness(1.08);transform:translateY(-1px)}
.submit:active{transform:scale(.99)}
.submit:focus-visible{outline:none;box-shadow:var(--ring),0 12px 26px -10px rgba(255,138,31,.8)}
.submit:disabled{cursor:wait;filter:saturate(.7) brightness(.95);transform:none}
.submit .spin{display:none;width:18px;height:18px;margin:auto;border-radius:50%;border:2.5px solid rgba(26,14,0,.3);border-top-color:#1a0e00;animation:spin .7s linear infinite}
.submit.loading .label{display:none}.submit.loading .spin{display:block}
@keyframes spin{to{transform:rotate(360deg)}}
.foot{margin-top:18px;display:flex;align-items:center;justify-content:center;gap:7px;font-size:12px;color:var(--sub)}
.foot svg{width:14px;height:14px}
@media(max-width:420px){body{padding:16px}.box{padding:26px 20px 22px}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style></head><body>
<main class="shell">
  <div class="brand">
    <div class="mark" aria-hidden="true">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2l8 4v6c0 5-3.4 8.6-8 10-4.6-1.4-8-5-8-10V6l8-4z"/><path d="M9 12l2 2 4-4"/></svg>
    </div>
    <h1>TNDragon Tool</h1>
    <p>Hệ thống quản trị license &amp; thanh toán</p>
  </div>
  <form class="box" method="post" id="login-form" autocomplete="on">
    <h2>Đăng nhập quản trị</h2>
    <div class="hint">Vui lòng nhập thông tin để tiếp tục.</div>
    {% if error %}<div class="error" role="alert">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 8v5M12 16.5v.5"/></svg>
      <span>{{ error }}</span></div>{% endif %}
    <div class="field">
      <label for="username">Tài khoản</label>
      <div class="control">
        <svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-7 8-7s8 3 8 7"/></svg>
        <input id="username" name="username" placeholder="Nhập tài khoản" autocomplete="username" autocapitalize="none" spellcheck="false" required autofocus>
      </div>
    </div>
    <div class="field">
      <label for="password">Mật khẩu</label>
      <div class="control">
        <svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 018 0v4"/></svg>
        <input id="password" type="password" name="password" placeholder="Nhập mật khẩu" autocomplete="current-password" required>
        <button type="button" class="eye" id="toggle-pw" aria-label="Hiện hoặc ẩn mật khẩu">
          <svg class="show" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>
          <svg class="off" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3l18 18"/><path d="M10.6 5.1A10.7 10.7 0 0112 5c6.4 0 10 7 10 7a17 17 0 01-3.2 4M6.5 6.6C3.6 8.4 2 12 2 12s3.6 7 10 7c1.7 0 3.2-.4 4.5-1"/><path d="M9.9 9.9a3 3 0 004.2 4.2"/></svg>
        </button>
      </div>
      <div class="caps" id="caps">⚠ Caps Lock đang bật</div>
    </div>
    <button class="submit" type="submit" id="submit"><span class="label">ĐĂNG NHẬP</span><span class="spin" aria-hidden="true"></span></button>
    <div class="foot">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 018 0v4"/></svg>
      Kết nối bảo mật · Chỉ dành cho quản trị viên
    </div>
  </form>
</main>
<script>
(function(){
  var pw=document.getElementById('password'),eye=document.getElementById('toggle-pw'),
      caps=document.getElementById('caps'),form=document.getElementById('login-form'),
      btn=document.getElementById('submit');
  eye.addEventListener('click',function(){
    var show=pw.type==='password';
    pw.type=show?'text':'password';
    eye.classList.toggle('on',show);
    pw.focus();
  });
  function checkCaps(e){
    if(e.getModifierState){caps.classList.toggle('visible',e.getModifierState('CapsLock'));}
  }
  pw.addEventListener('keydown',checkCaps);
  pw.addEventListener('keyup',checkCaps);
  pw.addEventListener('blur',function(){caps.classList.remove('visible');});
  form.addEventListener('submit',function(){
    btn.classList.add('loading');
    setTimeout(function(){btn.disabled=true;},0);
  });
  window.addEventListener('pageshow',function(){btn.classList.remove('loading');btn.disabled=false;});
  var err=document.querySelector('.error');
  if(err){document.getElementById('username').focus();}
})();
</script>
</body></html>'''

def github_enabled():
    # Repo Public có thể đọc khi chưa cấu hình token; token chỉ bắt buộc khi ghi.
    return bool(GITHUB_REPO)

def github_write_enabled():
    return bool(GITHUB_TOKEN and GITHUB_REPO)

def github_headers():
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    return headers

# sha của từng file lần cuối đọc/ghi: ghi lại không cần GET sha nữa (nhanh hơn ~1 lượt gọi GitHub mỗi lần ghi).
_GITHUB_SHA_CACHE = {}

def github_read_json(path, fallback):
    if not github_enabled():
        return fallback
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{path}"
    response = requests.get(url, headers=github_headers(), params={"ref": GITHUB_BRANCH}, timeout=12)
    if response.status_code == 404:
        _GITHUB_SHA_CACHE.pop(path, None)
        return fallback
    response.raise_for_status()
    payload = response.json()
    if payload.get("sha"):
        _GITHUB_SHA_CACHE[path] = payload["sha"]
    encoded = payload.get("content", "")
    # utf-8-sig đọc được cả JSON thường lẫn file có BOM do Windows/PowerShell tạo.
    return json.loads(base64.b64decode(encoded).decode("utf-8-sig"))

def github_write_json(path, value, message):
    if not github_write_enabled():
        return False
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{path}"
    content = base64.b64encode(json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii")

    def fetch_sha():
        current = requests.get(url, headers=github_headers(), params={"ref": GITHUB_BRANCH}, timeout=12)
        return current.json().get("sha") if current.status_code == 200 else None

    def put(sha):
        body = {"message": message, "content": content, "branch": GITHUB_BRANCH}
        if sha:
            body["sha"] = sha
        return requests.put(url, headers=github_headers(), json=body, timeout=15)

    sha = _GITHUB_SHA_CACHE.get(path)
    if sha is None:
        sha = fetch_sha()
    response = put(sha)
    if response.status_code in (409, 422):
        # sha trong cache đã cũ (file vừa bị ghi nơi khác): lấy sha mới nhất rồi ghi lại, vẫn bắt buộc phải ghi thành công.
        response = put(fetch_sha())
    response.raise_for_status()
    new_sha = (response.json().get("content") or {}).get("sha")
    if new_sha:
        _GITHUB_SHA_CACHE[path] = new_sha
    else:
        _GITHUB_SHA_CACHE.pop(path, None)
    return True

def github_data_path(local_path):
    return GITHUB_DATA_PATHS.get(local_path, local_path)

def persistent_json_read(local_path, fallback):
    if github_enabled():
        try:
            return github_read_json(github_data_path(local_path), fallback)
        except Exception as exc:
            app.logger.error("GitHub %s read failed: %s", local_path, exc)
    return fallback

def persistent_json_write(local_path, value, message):
    if github_write_enabled():
        try:
            github_write_json(github_data_path(local_path), value, message)
            return True
        except Exception as exc:
            app.logger.error("GitHub %s write failed: %s", local_path, exc)
    return False

def load_payment_orders():
    if github_enabled():
        try:
            data = github_read_json(GITHUB_ORDERS_PATH, [])
            return data if isinstance(data, list) else []
        except Exception as exc:
            app.logger.error("GitHub payment_orders read failed: %s", exc)
    if not os.path.exists(PAYMENT_ORDERS_FILE):
        return []
    try:
        with open(PAYMENT_ORDERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []

def save_payment_orders(orders):
    if github_enabled():
        github_write_json(GITHUB_ORDERS_PATH, orders, "Update payment orders")
        return
    tmp = PAYMENT_ORDERS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(orders, f, ensure_ascii=False, indent=2)
    os.replace(tmp, PAYMENT_ORDERS_FILE)

def load_payment_config():
    cfg = load_config()
    gateway = str(cfg.get('payment_gateway') or 'sepay').strip().lower()
    if gateway not in PAYMENT_GATEWAYS:
        gateway = 'sepay'
    limits = cfg.get('payment_limits') if isinstance(cfg.get('payment_limits'), dict) else {}
    adjustments = cfg.get('payment_usage_adjustment') if isinstance(cfg.get('payment_usage_adjustment'), dict) else {}
    totals = cfg.get('payment_usage_totals') if isinstance(cfg.get('payment_usage_totals'), dict) else {}
    return {
        'active_gateway': gateway,
        'limits': {
            'sepay': int(limits.get('sepay', SEPAY_FREE_LIMIT) or 0),
        },
        'adjustments': adjustments,
        'totals': totals,
    }

def payment_usage():
    orders = load_payment_orders()
    cfg = load_payment_config()
    now = now_vn()
    month_key = now.strftime('%Y-%m')
    result = {}
    for gateway in PAYMENT_GATEWAYS:
        rows = [
            order for order in orders
            if order.get('status') == 'paid'
            and str(order.get('gateway') or 'sepay').lower() == gateway
        ]
        month_rows = [
            order for order in rows
            if str(order.get('paid_at') or order.get('created_at') or '').startswith(month_key)
        ]
        adjustment = int(cfg['adjustments'].get(month_key, 0) or 0) if gateway == 'sepay' else 0
        total_map = cfg['totals']
        if gateway == 'sepay' and month_key in total_map:
            month_used = int(total_map[month_key] or 0)
        else:
            month_used = len(month_rows) + adjustment
            if gateway == 'sepay':
                app_cfg = load_config()
                saved_totals = app_cfg.get('payment_usage_totals') if isinstance(app_cfg.get('payment_usage_totals'), dict) else {}
                saved_totals[month_key] = month_used
                app_cfg['payment_usage_totals'] = saved_totals
                save_config(app_cfg)
        result[gateway] = {
            'total': len(rows), 'month': month_used,
            'actual_month': len(month_rows), 'adjustment': adjustment,
        }
    return result

def record_payment_usage(month_key=None):
    month_key = month_key or now_vn().strftime('%Y-%m')
    app_cfg = load_config()
    totals = app_cfg.get('payment_usage_totals') if isinstance(app_cfg.get('payment_usage_totals'), dict) else {}
    adjustments = app_cfg.get('payment_usage_adjustment') if isinstance(app_cfg.get('payment_usage_adjustment'), dict) else {}
    alerted = app_cfg.get('payment_usage_alerted') if isinstance(app_cfg.get('payment_usage_alerted'), dict) else {}
    if month_key in totals:
        totals[month_key] = int(totals.get(month_key, 0) or 0) + 1
    else:
        totals[month_key] = 1 + int(adjustments.get(month_key, 0) or 0)
    app_cfg['payment_usage_totals'] = totals
    limit = int((app_cfg.get('payment_limits') or {}).get('sepay', SEPAY_FREE_LIMIT) or 0)
    reached_limit = bool(limit and int(totals[month_key]) >= limit)
    should_alert = reached_limit and not bool(alerted.get(month_key))
    app_cfg['payment_usage_alerted'] = alerted
    save_config(app_cfg)
    if should_alert:
        if notify_telegram_sepay_exhausted(month_key, int(totals[month_key]), limit):
            alerted[month_key] = True
            app_cfg['payment_usage_alerted'] = alerted
            save_config(app_cfg)
    return int(totals[month_key])

def payment_webhook_authorized():
    if not SEPAY_WEBHOOK_API_KEY:
        return False
    auth = request.headers.get('Authorization', '')
    return auth == 'Apikey ' + SEPAY_WEBHOOK_API_KEY

def build_payment_qr(amount, content):
    return SEPAY_QR_TEMPLATE.format(
        account=quote(SEPAY_ACCOUNT_NO),
        bank=quote(SEPAY_BANK_CODE),
        amount=int(amount),
        content=quote(content),
    )

def notify_telegram_payment(order, transaction_id):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        app.logger.warning("Telegram payment notification skipped: thiếu TELEGRAM_BOT_TOKEN hoặc TELEGRAM_CHAT_ID")
        return
    paid_at = order.get('paid_at') or now_vn().isoformat()
    try:
        paid_at_display = parse_datetime(str(paid_at)).astimezone(TZ_VN).strftime('%d/%m/%Y %H:%M:%S')
    except Exception:
        paid_at_display = str(paid_at)
    amount = int(order.get('amount', 0))
    amount_display = f"{amount:,}".replace(',', '.')
    message = (
        "✅ THANH TOÁN THÀNH CÔNG\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"👤 Tên người dùng: {order.get('name', '')}\n"
        f"🖥️ Machine ID: {order.get('machine_id', '')}\n"
        f"📦 Gói gia hạn: {order.get('days', 0)} ngày\n"
        f"💰 Số tiền: {amount_display} VND\n"
        f"🧾 Mã đơn: {order.get('order_id', '')}\n"
        f"🔖 Mã giao dịch: {transaction_id}\n"
        f"💬 Nội dung: {order.get('transfer_content', '')}\n"
        f"🕒 Thời gian: {paid_at_display}"
    )
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": message},
            timeout=8,
        )
        if not response.ok:
            app.logger.warning("Telegram payment notification failed: %s", response.text[:300])
        else:
            app.logger.info("Telegram payment notification sent: order=%s", order.get('order_id'))
    except Exception as exc:
        app.logger.warning("Telegram payment notification error: %s", exc)

def notify_telegram_text(message):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return False
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": message},
            timeout=8,
        )
        if not response.ok:
            app.logger.warning("Telegram notification failed: %s", response.text[:300])
            return False
        return True
    except Exception as exc:
        app.logger.warning("Telegram notification error: %s", exc)
        return False

def notify_zalo_room_started(info):
    if not ZALO_BOT_TOKEN or not ZALO_CHAT_ID:
        return False
    if load_config().get('zalo_share_room', True) is False:
        return False
    mode = str(info.get('mode') or '').strip()
    if mode != 'Xả Thẻ':
        return False
    option = str(info.get('option') or info.get('map') or '').strip()
    map_name = option or mode or 'Không rõ'
    level = str(info.get('level') or '').strip() or 'Không rõ'
    change_enabled = bool(info.get('change_level_enabled'))
    if change_enabled:
        minutes = str(info.get('change_level_minutes') or '').strip() or '?'
        target = str(info.get('change_level_target') or '').strip() or '?'
        change_text = f"On - {minutes} phút -> {target}"
    else:
        change_text = 'Off'
    message = (
        '🔔 THÔNG BÁO\n\n'
        f"Mode: {mode or 'Không rõ'}\n"
        f"ID: {info.get('machine_id', '')}\n"
        f"Map: {map_name}\n"
        f"Lever: {level}\n"
        f"Đổi Lever: {change_text}\n"
        f"Thời gian: {now_vn().strftime('%d/%m/%Y %H:%M:%S')}"
    )
    try:
        response = requests.post(
            f"https://bot-api.zaloplatforms.com/bot{ZALO_BOT_TOKEN}/sendMessage",
            json={'chat_id': ZALO_CHAT_ID, 'text': message},
            timeout=8,
        )
        result = response.json()
        if response.ok and result.get('ok') is not False:
            return True
        app.logger.warning('Zalo room notification failed: %s', response.text[:300])
    except Exception as exc:
        app.logger.warning('Zalo room notification error: %s', exc)
    return False
def notify_telegram_sepay_exhausted(month_key, used, limit):
    return notify_telegram_text(
        "⚠️ SEPAY HẾT LƯỢT\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"📅 Tháng: {month_key}\n"
        f"📊 Đã dùng: {used}/{limit} lượt\n"
        "⛔ Đã tạm khóa tạo QR/đơn mới."
    )
# ── Timezone UTC+7 ────────────────────────────────────────────────────────────
TZ_VN = timezone(timedelta(hours=7))

def now_vn():
    return datetime.now(TZ_VN)

def today():
    return now_vn().replace(hour=0, minute=0, second=0, microsecond=0)

def parse_date(iso_str):
    dt = datetime.fromisoformat(iso_str)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TZ_VN)
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)

def parse_datetime(iso_str):
    dt = datetime.fromisoformat(iso_str)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TZ_VN)
    return dt

def compute_extended_expiry(current_expires_at, days, now=None):
    """Hạn mới khi gia hạn `days` ngày (không làm tròn về cuối ngày nữa).

    - Còn hạn: cộng đúng `days` ngày vào hạn hiện tại (giữ nguyên giờ phút giây).
    - Hết hạn / mới: tính từ thời điểm hiện tại, làm tròn LÊN phút kế tiếp để đồng hồ hiển thị
      "đúng N ngày" thay vì N ngày trừ vài giây.
    """
    now = now or now_vn()
    current = None
    if current_expires_at:
        try:
            current = parse_datetime(str(current_expires_at))
        except ValueError:
            current = None
    if current is not None and current > now:
        new_expiry = current + timedelta(days=int(days))
    else:
        new_expiry = (now + timedelta(days=int(days))).replace(second=0, microsecond=0) + timedelta(minutes=1)
    return new_expiry.strftime('%Y-%m-%dT%H:%M:%S')

def load_licenses():
    if github_enabled():
        try:
            data = github_read_json(GITHUB_LICENSES_PATH, [])
            return data if isinstance(data, list) else []
        except Exception as exc:
            app.logger.error("GitHub licenses read failed: %s", exc)
    if not os.path.exists(LICENSES_FILE):
        return []
    with open(LICENSES_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_licenses(licenses):
    if github_enabled():
        github_write_json(GITHUB_LICENSES_PATH, licenses, "Update licenses")
        return
    with open(LICENSES_FILE, 'w', encoding='utf-8') as f:
        json.dump(licenses, f, ensure_ascii=False, indent=2)

def load_bug_licenses():
    if github_enabled():
        data = persistent_json_read(BUG_LICENSES_FILE, [])
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            return [data]
        return []
    if not os.path.exists(BUG_LICENSES_FILE):
        return []
    try:
        with open(BUG_LICENSES_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            return [data]
        return []
    except Exception:
        return []

def save_bug_licenses(licenses):
    if persistent_json_write(BUG_LICENSES_FILE, licenses, "Update bug licenses"):
        return
    with open(BUG_LICENSES_FILE, 'w', encoding='utf-8') as f:
        json.dump(licenses, f, ensure_ascii=False, indent=2)

def load_callboss_accounts():
    if github_enabled():
        data = persistent_json_read(CALLBOSS_ACCOUNTS_FILE, [])
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            return [data]
        return []
    if not os.path.exists(CALLBOSS_ACCOUNTS_FILE):
        return []
    try:
        with open(CALLBOSS_ACCOUNTS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            return [data]
        return []
    except Exception:
        return []

def save_callboss_accounts(accounts):
    if persistent_json_write(CALLBOSS_ACCOUNTS_FILE, accounts, "Update Call Boss accounts"):
        return
    with open(CALLBOSS_ACCOUNTS_FILE, 'w', encoding='utf-8') as f:
        json.dump(accounts, f, ensure_ascii=False, indent=2)

def load_room_info():
    # roomInfo là dữ liệu trạng thái online, cập nhật liên tục; không commit GitHub.
    if not os.path.exists(ROOM_INFO_FILE):
        return {}
    try:
        with open(ROOM_INFO_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}
        now = now_vn()
        active = {}
        for machine_id, info in data.items():
            if not isinstance(info, dict):
                continue
            try:
                last_seen = datetime.fromisoformat(str(info.get('updated_at', '')))
                if last_seen.tzinfo is None:
                    last_seen = last_seen.replace(tzinfo=TZ_VN)
                fresh = (now - last_seen).total_seconds() <= ROOM_INFO_TIMEOUT_SECONDS
            except (TypeError, ValueError):
                fresh = False
            if fresh:
                active[machine_id] = info
        if len(active) != len(data):
            with open(ROOM_INFO_FILE, 'w', encoding='utf-8') as f:
                json.dump(active, f, ensure_ascii=False, indent=2)
        return active
    except Exception:
        return {}

def save_room_info(data):
    with open(ROOM_INFO_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_callboss_online_raw():
    if not os.path.exists(CALLBOSS_ONLINE_FILE):
        return {}
    try:
        with open(CALLBOSS_ONLINE_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}

def save_callboss_online(data):
    with open(CALLBOSS_ONLINE_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_callboss_online():
    now = now_vn()
    raw = load_callboss_online_raw()
    online = {}
    for username, info in raw.items():
        try:
            last_seen = datetime.fromisoformat(info.get('last_seen', ''))
            if last_seen.tzinfo is None:
                last_seen = last_seen.replace(tzinfo=TZ_VN)
            if (now - last_seen).total_seconds() <= ONLINE_TIMEOUT_SECONDS:
                online[username] = info
        except Exception:
            pass
    if len(online) != len(raw):
        save_callboss_online(online)
    return online

def load_callboss_nomac_online_raw():
    if not os.path.exists(CALLBOSS_NOMAC_ONLINE_FILE):
        return {}
    try:
        with open(CALLBOSS_NOMAC_ONLINE_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}

def save_callboss_nomac_online(data):
    with open(CALLBOSS_NOMAC_ONLINE_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_callboss_nomac_online():
    now = now_vn()
    raw = load_callboss_nomac_online_raw()
    online = {}
    for session_id, info in raw.items():
        try:
            last_seen = datetime.fromisoformat(info.get('last_seen', ''))
            if last_seen.tzinfo is None:
                last_seen = last_seen.replace(tzinfo=TZ_VN)
            if (now - last_seen).total_seconds() <= ONLINE_TIMEOUT_SECONDS:
                online[session_id] = info
        except Exception:
            pass
    if len(online) != len(raw):
        save_callboss_nomac_online(online)
    return online

def normalize_bug_license(item, index=0):
    return {
        'id': int(item.get('id') or index + 1),
        'name': str(item.get('name', '')).strip(),
        'machine_id': str(item.get('machine_id', '')).strip(),
        'active': bool(item.get('active', True)),
        'created_at': item.get('created_at') or now_vn().isoformat()
    }

def normalize_callboss_account(item, index=0):
    expires_at = item.get('expires_at') or '2099-12-31T23:59:59'
    if len(str(expires_at)) == 10:
        expires_at = str(expires_at) + 'T23:59:59'
    return {
        'id': int(item.get('id') or index + 1),
        'username': str(item.get('username', '')).strip(),
        'password': str(item.get('password', '')).strip(),
        'name': str(item.get('name', '')).strip(),
        'permission': str(item.get('permission', '')).strip().upper(),
        'expires_at': str(expires_at).strip(),
        'active': bool(item.get('active', True)),
        'created_at': item.get('created_at') or now_vn().isoformat()
    }

def load_config():
    if github_enabled():
        data = persistent_json_read(CONFIG_FILE, {'room_name': '', 'zalo_share_room': True})
        if not isinstance(data, dict):
            data = {'room_name': '', 'zalo_share_room': True}
        data.setdefault('zalo_share_room', True)
        return data
    if not os.path.exists(CONFIG_FILE):
        return {'room_name': '', 'zalo_share_room': True}
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        data = json.load(f)
    if not isinstance(data, dict):
        data = {'room_name': ''}
    data.setdefault('zalo_share_room', True)
    return data

def save_config(cfg):
    if persistent_json_write(CONFIG_FILE, cfg, "Update app config"):
        return
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

def load_version_config():
    if github_enabled():
        data = persistent_json_read(PHIENBAN_FILE, {})
        if isinstance(data, dict):
            return {
                'version': str(data.get('version') or '').strip(),
                'updated_at': data.get('updated_at') or '',
                'release_notes': str(data.get('release_notes') or '').strip(),
                'updater_version': str(data.get('updater_version') or '').strip(),
            }
        return {'version': '', 'updated_at': '', 'release_notes': '', 'updater_version': ''}
    if not os.path.exists(PHIENBAN_FILE):
        return {'version': '', 'updated_at': '', 'release_notes': ''}
    try:
        with open(PHIENBAN_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if isinstance(data, dict):
            return {
                'version': str(data.get('version') or '').strip(),
                'updated_at': data.get('updated_at') or '',
                'release_notes': str(data.get('release_notes') or '').strip(),
                'updater_version': str(data.get('updater_version') or '').strip(),
            }
    except Exception:
        pass
    return {'version': '', 'updated_at': '', 'release_notes': '', 'updater_version': ''}

def save_version_config(version, release_notes='', updater_version=''):
    data = {
        'version': str(version).strip(),
        'updated_at': now_vn().isoformat(),
        'release_notes': str(release_notes or '').strip(),
        'updater_version': str(updater_version or '').strip(),
    }
    if not persistent_json_write(PHIENBAN_FILE, data, "Update version metadata"):
        with open(PHIENBAN_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    return data

def parse_version(version):
    """So sánh 1.3 với 1.10 theo từng số, không so sánh chuỗi."""
    try:
        parts = [int(part) for part in str(version).strip().split('.')]
        return tuple(parts or [0])
    except (TypeError, ValueError):
        return None

def load_online():
    if not os.path.exists(ONLINE_FILE):
        return {}
    try:
        with open(ONLINE_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}

def save_online(data):
    with open(ONLINE_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_online_key(machine_id, device_id=None):
    return (device_id or machine_id or '').strip()

def get_online_info():
    now = now_vn()
    raw = load_online()
    online = {}
    for online_id, info in raw.items():
        try:
            last_seen = datetime.fromisoformat(info.get('last_seen', ''))
            if last_seen.tzinfo is None:
                last_seen = last_seen.replace(tzinfo=TZ_VN)
            if (now - last_seen).total_seconds() <= ONLINE_TIMEOUT_SECONDS:
                online[online_id] = info
        except Exception:
            pass
    if len(online) != len(raw):
        save_online(online)
    return {
        'count': len(online),
        'timeout_seconds': ONLINE_TIMEOUT_SECONDS,
        'users': [
            {
                'online_id': online_id,
                'machine_id': info.get('machine_id', online_id),
                'device_id': info.get('device_id', online_id),
                'device_name': info.get('device_name', ''),
                'name': info.get('name', ''),
                'version': info.get('version', ''),
                'last_seen': info.get('last_seen', '')
            }
            for online_id, info in sorted(online.items(), key=lambda item: item[1].get('last_seen', ''), reverse=True)
        ]
    }

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_files_info():
    files = []
    for fname in os.listdir(UPLOAD_FOLDER):
        fpath = os.path.join(UPLOAD_FOLDER, fname)
        if os.path.isfile(fpath):
            stat = os.stat(fpath)
            size_kb = round(stat.st_size / 1024, 1)
            files.append({
                'name': fname,
                'size': size_kb,
                'uploaded_at': datetime.fromtimestamp(stat.st_mtime, tz=TZ_VN).strftime('%Y-%m-%d %H:%M')
            })
    return sorted(files, key=lambda x: x['uploaded_at'], reverse=True)

def normalize_permissions(raw):
    raw = raw if isinstance(raw, dict) else {}
    combos = raw.get('allowed_combos', [])
    clean = []
    seen = set()
    if isinstance(combos, list):
        for item in combos:
            mode = option = ''
            if isinstance(item, dict):
                mode = str(item.get('mode', '')).strip()
                option = str(item.get('option', '')).strip()
            elif isinstance(item, (list, tuple)) and len(item) >= 2:
                mode = str(item[0]).strip()
                option = str(item[1]).strip()
            key = (mode, option)
            if mode and option and key not in seen:
                clean.append({'mode': mode, 'option': option})
                seen.add(key)
    return {
        'allow_change_card': bool(raw.get('allow_change_card', False)),
        'allowed_combos': clean,
    }

@app.route("/backgroup.jpg")
def login_background():
    return send_from_directory(".", "backgroup.jpg")

@app.route("/favicon.ico")
def favicon():
    return send_from_directory(".", "Mario.ico")


# ===== PWA (cài app lên điện thoại) =====
_PWA_ICON_CACHE = {}

def _build_pwa_icon(size, maskable=False):
    import zlib, struct
    from io import BytesIO
    try:
        from PIL import Image, ImageDraw, ImageFont
        scale = 4
        S = size * scale
        img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
        grad = Image.new('RGBA', (S, S))
        px = grad.load()
        for y in range(S):
            for x in range(S):
                t = (x + y) / (2.0 * S)
                px[x, y] = (255, int(138 - 74 * t), int(31 + 78 * t), 255)
        mask = Image.new('L', (S, S), 0)
        d = ImageDraw.Draw(mask)
        if maskable:
            d.rectangle((0, 0, S, S), fill=255)
        else:
            d.rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * 0.22), fill=255)
        img.paste(grad, (0, 0), mask)
        draw = ImageDraw.Draw(img)
        font = None
        for name in ('Roboto-Regular.ttf', 'arialbd.ttf', 'DejaVuSans-Bold.ttf'):
            try:
                font = ImageFont.truetype(name, int(S * (0.30 if maskable else 0.38)))
                break
            except Exception:
                continue
        if font is None:
            font = ImageFont.load_default()
        draw.text((S / 2, S / 2), 'TN', fill=(255, 255, 255, 255), font=font, anchor='mm')
        img = img.resize((size, size), Image.LANCZOS)
        buf = BytesIO()
        img.save(buf, 'PNG')
        return buf.getvalue()
    except Exception:
        # Không có Pillow: vẽ nền gradient bằng zlib thuần
        raw = bytearray()
        for y in range(size):
            raw.append(0)
            for x in range(size):
                t = (x + y) / (2.0 * size)
                raw += bytes((255, int(138 - 74 * t), int(31 + 78 * t)))
        def chunk(tag, data):
            c = struct.pack('>I', len(data)) + tag + data
            return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
        return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b''))

@app.context_processor
def inject_pwa_head():
    return {'pwa_head': PWA_HEAD}

@app.route('/pwa-icon-<int:size>.png')
def pwa_icon(size):
    if size not in (180, 192, 512):
        return ('', 404)
    maskable = request.args.get('m') == '1'
    key = (size, maskable)
    if key not in _PWA_ICON_CACHE:
        _PWA_ICON_CACHE[key] = _build_pwa_icon(size, maskable)
    resp = app.response_class(_PWA_ICON_CACHE[key], mimetype='image/png')
    resp.headers['Cache-Control'] = 'public, max-age=86400'
    return resp

@app.route('/manifest.webmanifest')
def pwa_manifest():
    data = {
        'name': 'TNDragon Admin',
        'short_name': 'TNDragon',
        'description': 'Quản trị license TNDragon',
        'start_url': '/',
        'scope': '/',
        'display': 'standalone',
        'orientation': 'portrait',
        'background_color': '#0a0d14',
        'theme_color': '#0a0d14',
        'lang': 'vi',
        'icons': [
            {'src': '/pwa-icon-192.png', 'sizes': '192x192', 'type': 'image/png', 'purpose': 'any'},
            {'src': '/pwa-icon-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any'},
            {'src': '/pwa-icon-512.png?m=1', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'},
        ],
    }
    resp = app.response_class(json.dumps(data, ensure_ascii=False), mimetype='application/manifest+json')
    resp.headers['Cache-Control'] = 'no-cache'
    return resp

PWA_SW_JS = """
const CACHE = 'tndragon-shell-v1';
self.addEventListener('install', function(e){ self.skipWaiting(); });
self.addEventListener('activate', function(e){
  e.waitUntil(caches.keys().then(function(keys){
    return Promise.all(keys.filter(function(k){ return k !== CACHE; }).map(function(k){ return caches.delete(k); }));
  }).then(function(){ return self.clients.claim(); }));
});
self.addEventListener('fetch', function(e){
  var req = e.request;
  if (req.method !== 'GET') return;
  var url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (req.mode === 'navigate') {
    e.respondWith(fetch(req).catch(function(){
      return new Response('<meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><body style="background:#0a0d14;color:#f1f5fb;font-family:sans-serif;text-align:center;padding:60px 20px"><h2>Mất kết nối</h2><p>Không tải được TNDragon Admin. Kiểm tra mạng rồi mở lại.</p>', {headers: {'Content-Type': 'text/html; charset=utf-8'}});
    }));
  }
});
"""

@app.route('/sw.js')
def pwa_service_worker():
    resp = app.response_class(PWA_SW_JS, mimetype='application/javascript')
    resp.headers['Cache-Control'] = 'no-cache'
    resp.headers['Service-Worker-Allowed'] = '/'
    return resp

PWA_HEAD = (
    '<link rel="manifest" href="/manifest.webmanifest">'
    '<meta name="theme-color" content="#0a0d14">'
    '<meta name="mobile-web-app-capable" content="yes">'
    '<meta name="apple-mobile-web-app-capable" content="yes">'
    '<meta name="apple-mobile-web-app-title" content="TNDragon">'
    '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">'
    '<link rel="apple-touch-icon" href="/pwa-icon-180.png">'
    '<script>if("serviceWorker" in navigator){window.addEventListener("load",function(){navigator.serviceWorker.register("/sw.js").catch(function(){});});}</script>'
)

HTML = """
<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>TNDragon Tool</title>
<link rel="icon" href="/favicon.ico" type="image/x-icon">
{{ pwa_head|safe }}
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&family=Roboto+Mono:wght@400;500;700&display=swap" rel="stylesheet">
<script>try{var _t=localStorage.getItem("tn-theme");if(_t==="light")document.documentElement.setAttribute("data-theme","light");}catch(e){}</script>
<style>
  /* ===== Design tokens ===== */
  :root{
    --bg:#0a0d14;--card:#121722;--card2:#171d2b;--border:rgba(255,255,255,.09);
    --orange:#ff8a1f;--orange2:#e8740a;--green:#34d399;--red:#f87171;
    --amber:#fbbf24;--cyan:#38d5f5;--text:#f1f5fb;--sub:#9aa7bd;
    --surface:rgba(18,23,34,.78);--surface-2:rgba(255,255,255,.035);
    --line:rgba(255,255,255,.08);--line-strong:rgba(255,255,255,.16);
    --radius:14px;--radius-sm:9px;
    --shadow:0 10px 30px -12px rgba(0,0,0,.65),0 2px 6px rgba(0,0,0,.25);
    --ring:0 0 0 3px rgba(255,138,31,.22);
    --ov1:rgba(6,8,14,.80);--ov2:rgba(6,8,14,.90);
    --header-bg:rgba(10,13,20,.72);--input-bg:rgba(8,11,18,.65);--input-bg-f:rgba(8,11,18,.85);
    --modal-bg:linear-gradient(180deg,#171d2b,#121722);--modal-ov:rgba(3,5,10,.72);--toast-bg:rgba(18,23,34,.96);
    --api-bg:rgba(4,6,11,.7);--thead:rgba(255,255,255,.045);--nav-bg:rgba(255,255,255,.04);--opt-bg:#121722;
    --hover-soft:rgba(255,255,255,.06);--scroll:rgba(255,255,255,.14);--title:#ff8a1f;
  }
  html[data-theme=light]{
    --bg:#f3f5fa;--card:#ffffff;--card2:#f6f8fc;--border:rgba(15,23,42,.10);
    --orange:#f26a00;--orange2:#d95d00;--green:#0f9f6e;--red:#dc3b3b;
    --amber:#c98a00;--cyan:#0b8fb5;--text:#1b2433;--sub:#5d6b82;
    --surface:rgba(255,255,255,.88);--surface-2:rgba(15,23,42,.035);
    --line:rgba(15,23,42,.09);--line-strong:rgba(15,23,42,.18);
    --shadow:0 10px 30px -14px rgba(30,41,59,.25),0 2px 6px rgba(30,41,59,.06);
    --ring:0 0 0 3px rgba(242,106,0,.18);
    --ov1:rgba(243,245,250,.90);--ov2:rgba(236,240,248,.96);
    --header-bg:rgba(255,255,255,.80);--input-bg:rgba(255,255,255,.95);--input-bg-f:#ffffff;
    --modal-bg:linear-gradient(180deg,#ffffff,#f6f8fc);--modal-ov:rgba(30,41,59,.42);--toast-bg:rgba(255,255,255,.98);
    --api-bg:rgba(15,23,42,.04);--thead:rgba(15,23,42,.045);--nav-bg:rgba(15,23,42,.05);--opt-bg:#ffffff;
    --hover-soft:rgba(15,23,42,.06);--scroll:rgba(15,23,42,.22);--title:#d95d00;
  }
  html[data-theme=light] ::selection{color:#1b2433;}
  html[data-theme=light] .nav-tab.active,html[data-theme=light] .btn-orange,html[data-theme=light] .btn-confirm{color:#fff;}
  html[data-theme=light] .logout-tab:hover{color:#fff!important;}
  html[data-theme=light] .stat-card::before{opacity:.22;}
  *{margin:0;padding:0;box-sizing:border-box;}
  html,body{width:100%;min-height:100%;}
  html{-webkit-text-size-adjust:100%;scroll-behavior:smooth;}
  body{background:linear-gradient(var(--ov1),var(--ov2)),url('/backgroup.jpg') center center/cover no-repeat fixed;
    color:var(--text);font-family:'Be Vietnam Pro',system-ui,-apple-system,'Segoe UI',sans-serif;
    min-height:100vh;font-size:14px;line-height:1.5;-webkit-font-smoothing:antialiased;}
  ::selection{background:rgba(255,138,31,.35);color:#fff;}
  ::-webkit-scrollbar{width:10px;height:10px;}
  ::-webkit-scrollbar-track{background:transparent;}
  ::-webkit-scrollbar-thumb{background:var(--scroll);border-radius:10px;border:2px solid transparent;background-clip:padding-box;}
  ::-webkit-scrollbar-thumb:hover{background:rgba(255,255,255,.26);background-clip:padding-box;border:2px solid transparent;}

  /* ===== Header / navigation ===== */
  .header{background:var(--header-bg);backdrop-filter:blur(16px) saturate(140%);-webkit-backdrop-filter:blur(16px) saturate(140%);
    border-bottom:1px solid var(--line);padding:0 32px;
    display:flex;align-items:center;justify-content:space-between;height:64px;overflow-x:auto;overflow-y:hidden;white-space:nowrap;
    position:sticky;top:0;z-index:100;}
  .header>div:first-child{display:flex;align-items:center;flex-wrap:nowrap!important;min-width:max-content;}
  .header::before{content:'';position:absolute;top:0;left:0;right:0;height:2px;
    background:linear-gradient(90deg,var(--orange),#ff5e62 45%,var(--cyan));opacity:.95;}
  .logo{font-family:'Roboto Mono',monospace;font-size:18px;font-weight:700;color:var(--text);letter-spacing:1.5px;
    display:flex;align-items:center;gap:10px;}
  .logo::before{content:'';width:10px;height:10px;border-radius:50%;background:linear-gradient(135deg,var(--orange),#ff5e62);
    box-shadow:0 0 0 4px rgba(255,138,31,.18),0 0 18px rgba(255,138,31,.55);}
  .logo span{color:var(--sub);font-size:13px;margin-left:8px;}
  .logo-room{font-family:'Roboto Mono',monospace;font-size:12px;color:var(--cyan);
    margin-left:12px;padding:3px 10px;border:1px solid rgba(56,213,245,.3);
    border-radius:6px;background:rgba(56,213,245,.07);}
  .nav-tabs{display:flex;gap:4px;margin-left:28px;flex-shrink:0;padding:4px;border-radius:12px;
    background:var(--nav-bg);border:1px solid var(--line);}
  .nav-tab{padding:8px 16px;border-radius:9px;cursor:pointer;font-size:12px;font-weight:700;
    letter-spacing:.8px;border:1px solid transparent;transition:background .18s,color .18s,box-shadow .18s,border-color .18s;
    color:var(--sub);user-select:none;}
  .nav-tab.active{background:linear-gradient(135deg,var(--orange),var(--orange2));color:#1a0e00;
    box-shadow:0 4px 14px -4px rgba(255,138,31,.65);}
  .nav-tab:not(.active):hover{background:var(--hover-soft);color:var(--text);}
  .logout-tab{background:rgba(56,213,245,.08);border-color:rgba(56,213,245,.3);color:var(--cyan)!important;}
  .logout-tab:hover{background:var(--cyan)!important;border-color:var(--cyan);color:#06141b!important;}
  .header-right{display:flex;gap:10px;align-items:center;flex-shrink:0;white-space:nowrap;}
  .badge{font-family:'Roboto Mono',monospace;font-size:11px;padding:4px 10px;border-radius:999px;border:1px solid;white-space:nowrap;display:inline-flex;align-items:center;}
  .badge-green{color:var(--green);border-color:rgba(52,211,153,.45);background:rgba(52,211,153,.09);}
  .badge-red{color:var(--red);border-color:rgba(248,113,113,.45);background:rgba(248,113,113,.09);}
  .badge-amber{color:var(--amber);border-color:rgba(251,191,36,.45);background:rgba(251,191,36,.09);}

  /* ===== Header v2 ===== */
  .header{height:68px;padding:0 28px;gap:24px;}
  .header::before{height:3px;background:linear-gradient(90deg,var(--orange),#ff5e62 40%,#a855f7 70%,var(--cyan));}
  .header>div:first-child{gap:26px!important;}
  .logo::before{display:none;}
  .logo{gap:12px;letter-spacing:0;}
  .logo .logo-mark{width:38px;height:38px;border-radius:12px;margin:0;display:inline-flex;align-items:center;justify-content:center;
    font-size:15px;font-weight:800;letter-spacing:.5px;color:#fff;background:linear-gradient(135deg,var(--orange),#ff4d6d);
    box-shadow:0 8px 20px -6px rgba(255,100,60,.7),inset 0 1px 0 rgba(255,255,255,.35);}
  .logo .logo-text{display:flex;flex-direction:column;margin:0;font-size:17px;font-weight:800;line-height:1.15;color:var(--text);
    font-family:'Be Vietnam Pro',sans-serif;letter-spacing:.2px;}
  .logo .logo-text small{font-size:10.5px;font-weight:600;color:var(--sub);letter-spacing:1.6px;text-transform:uppercase;margin:2px 0 0;}
  .nav-tabs{margin-left:0;background:transparent;border:none;padding:0;gap:6px;}
  .nav-tab{padding:9px 15px;font-size:12px;letter-spacing:.4px;border-radius:10px;color:var(--sub);}
  .nav-tab.active{background:linear-gradient(135deg,var(--orange),var(--orange2));color:#fff;box-shadow:0 8px 18px -8px rgba(255,138,31,.8);}
  .nav-tab:not(.active):hover{background:var(--hover-soft);color:var(--text);}
  .header-right{gap:10px;}
  .logout-tab{background:rgba(248,113,113,.10)!important;border:1px solid rgba(248,113,113,.35)!important;color:var(--red)!important;
    padding:9px 14px;border-radius:10px;font-size:12px;}
  .logout-tab:hover{background:var(--red)!important;border-color:var(--red)!important;color:#fff!important;}
  .theme-toggle{border-radius:50%;width:40px;height:40px;}

  /* ===== Settings layout ===== */
  .settings-grid{align-items:stretch;}
  .setting-item{display:flex;flex-direction:column;}
  .setting-item .api-preview{margin-top:14px;}
  .setting-wide{grid-column:1/-1;}
  .ver-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.4fr);gap:16px;}
  .ver-col{display:flex;flex-direction:column;gap:14px;}
  .ver-notes{display:flex;flex-direction:column;}
  .status-box{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:16px;}
  .status-cell{display:flex;flex-direction:column;gap:4px;padding:12px 14px;border-radius:var(--radius-sm);background:var(--surface-2);
    border:1px solid var(--line);font-family:'Roboto Mono',monospace;font-size:13px;word-break:break-word;}
  .status-k{font-family:'Be Vietnam Pro',sans-serif;font-size:10.5px;color:var(--sub);text-transform:uppercase;letter-spacing:1px;}

  /* ===== Layout ===== */
  .main{width:100%;max-width:1800px;margin:0 auto;padding:32px clamp(16px,2vw,36px) 56px;}
  .tab-page{display:none;}
  .tab-page.active{display:block;animation:tn-fade .28s ease both;}
  @keyframes tn-fade{from{opacity:0;transform:translateY(6px);}to{opacity:1;transform:none;}}

  /* ===== Stat cards ===== */
  .stats{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-bottom:28px;}
  .stat-card{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);
    padding:20px 22px;position:relative;overflow:hidden;box-shadow:var(--shadow);
    backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);transition:transform .2s,border-color .2s;}
  .stat-card:hover{transform:translateY(-2px);border-color:var(--line-strong);}
  .stat-card::before{content:'';position:absolute;top:-40px;right:-40px;width:120px;height:120px;border-radius:50%;
    filter:blur(30px);opacity:.28;background:var(--accent,var(--cyan));pointer-events:none;}
  .stat-card::after{content:'';position:absolute;bottom:0;left:0;right:0;height:3px;background:var(--accent,var(--cyan));opacity:.9;}
  .stat-card.s-total{--accent:var(--cyan);}
  .stat-card.s-active{--accent:var(--green);}
  .stat-card.s-expired{--accent:var(--red);}
  .stat-card.s-warn{--accent:var(--amber);}
  .stat-card{background:linear-gradient(145deg,var(--surface),var(--surface));}
  .stat-card .stat-ico{position:absolute;right:18px;top:18px;width:38px;height:38px;border-radius:12px;display:flex;align-items:center;justify-content:center;
    font-size:19px;background:color-mix(in srgb,var(--accent,var(--cyan)) 16%,transparent);border:1px solid color-mix(in srgb,var(--accent,var(--cyan)) 35%,transparent);}
  .stat-card .stat-hint{font-size:11px;color:var(--sub);margin-top:8px;opacity:.85;}
  .stat-card.clickable{cursor:pointer;user-select:none;}
  .stat-card.clickable:hover{transform:translateY(-3px);border-color:var(--accent);box-shadow:var(--shadow),0 12px 28px -16px var(--accent);}
  .stat-card.clickable:focus-visible{outline:none;box-shadow:var(--ring);}
  .stat-card.clickable.active{border-color:var(--accent);box-shadow:0 0 0 2px var(--accent),0 16px 34px -16px var(--accent);
    background:linear-gradient(145deg,color-mix(in srgb,var(--accent) 14%,var(--surface)),var(--surface));}
  .stat-card.clickable.active .stat-hint{color:var(--accent);opacity:1;font-weight:600;}
  .stat-card.s-online{--accent:var(--green);}
  .stat-label{font-size:11px;font-weight:600;color:var(--sub);text-transform:uppercase;letter-spacing:1.2px;margin-bottom:10px;}
  .stat-num{font-family:'Roboto Mono',monospace;font-size:34px;font-weight:700;line-height:1.1;color:var(--accent,var(--text));}

  /* ===== Toolbar / theme toggle ===== */
  .list-tools{display:flex;align-items:center;gap:10px;flex-wrap:wrap;}
  .search-box{position:relative;}
  .search-box input{width:230px;padding:8px 12px 8px 34px;font-family:'Be Vietnam Pro',sans-serif;font-size:13px;}
  .search-box::before{content:'🔍';position:absolute;left:11px;top:50%;transform:translateY(-50%);font-size:12px;opacity:.6;pointer-events:none;}
  .filter-chip{display:none;align-items:center;gap:8px;padding:5px 6px 5px 12px;border-radius:999px;font-size:12px;font-weight:600;
    color:var(--accent,var(--orange));border:1px solid var(--accent,var(--orange));background:color-mix(in srgb,var(--accent,var(--orange)) 12%,transparent);}
  .filter-chip.show{display:inline-flex;}
  .filter-chip button{border:none;background:var(--hover-soft);color:inherit;width:20px;height:20px;border-radius:50%;cursor:pointer;font-size:12px;line-height:1;}
  .filter-chip button:hover{background:var(--accent,var(--orange));color:#fff;}
  .theme-toggle{width:38px;height:38px;border-radius:11px;border:1px solid var(--line-strong);background:var(--nav-bg);color:var(--text);
    cursor:pointer;font-size:17px;display:inline-flex;align-items:center;justify-content:center;transition:background .15s,transform .15s,border-color .15s;}
  .theme-toggle:hover{background:var(--hover-soft);border-color:var(--orange);transform:rotate(14deg);}
  .empty-row{text-align:center;color:var(--sub);padding:44px!important;}

  /* ===== Sections / cards ===== */
  .section-header{display:flex;align-items:center;justify-content:space-between;margin-bottom:14px;gap:12px;}
  .section-title{font-size:12px;font-weight:700;letter-spacing:1.8px;text-transform:uppercase;color:var(--title);
    display:flex;align-items:center;gap:10px;}
  .section-header .section-title::before{content:'';width:3px;height:14px;border-radius:3px;background:var(--orange);}
  .card-box{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:24px;margin-bottom:24px;
    box-shadow:var(--shadow);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);}

  /* ===== Forms ===== */
  .form-grid{display:grid;grid-template-columns:1fr 1fr 1fr auto;gap:14px;align-items:end;}
  .form-group{display:flex;flex-direction:column;gap:6px;}
  .form-label{font-size:11px;font-weight:600;color:var(--sub);text-transform:uppercase;letter-spacing:1px;}
  .form-input{background:var(--input-bg);border:1px solid var(--line-strong);border-radius:var(--radius-sm);
    padding:10px 14px;color:var(--text);font-family:'Roboto Mono',monospace;
    font-size:13px;outline:none;transition:border-color .15s,box-shadow .15s,background .15s;width:100%;}
  .form-input::placeholder{color:rgba(154,167,189,.55);}
  .form-input:hover{border-color:rgba(255,255,255,.26);}
  .form-input:focus{border-color:var(--orange);box-shadow:var(--ring);background:var(--input-bg-f);}
  select.form-input{appearance:none;-webkit-appearance:none;cursor:pointer;padding-right:34px;
    background-image:linear-gradient(45deg,transparent 50%,var(--sub) 50%),linear-gradient(135deg,var(--sub) 50%,transparent 50%);
    background-position:calc(100% - 18px) 50%,calc(100% - 13px) 50%;background-size:5px 5px,5px 5px;background-repeat:no-repeat;}
  select.form-input option{background:var(--opt-bg);color:var(--text);}
  input[type=checkbox]{accent-color:var(--orange);cursor:pointer;}
  .perm-box{margin-top:16px;border:1px dashed var(--line-strong);border-radius:var(--radius-sm);padding:16px;background:var(--surface-2);}
  .perm-note{font-size:12px;color:var(--sub);margin-bottom:12px;}
  .perm-row{display:grid;grid-template-columns:1fr 1fr 1.6fr auto auto;gap:12px;align-items:end;}
  .perm-text{min-height:64px;resize:vertical;line-height:1.45;}
  .perm-badges{display:flex;flex-wrap:wrap;gap:4px;max-width:300px;}
  .perm-badge{font-size:11px;padding:2px 8px;border:1px solid rgba(56,213,245,.4);color:var(--cyan);border-radius:999px;background:rgba(56,213,245,.07);}

  /* ===== Buttons ===== */
  .btn{padding:10px 20px;border-radius:var(--radius-sm);border:1px solid transparent;cursor:pointer;
    font-family:'Be Vietnam Pro',sans-serif;font-size:13px;font-weight:700;
    letter-spacing:.6px;transition:background .15s,transform .15s,box-shadow .15s,border-color .15s;white-space:nowrap;}
  .btn:active{transform:translateY(0) scale(.98);}
  .btn:focus-visible,.btn-cancel:focus-visible,.btn-confirm:focus-visible,.nav-tab:focus-visible{outline:none;box-shadow:var(--ring);}
  .btn-orange{background:linear-gradient(135deg,var(--orange),var(--orange2));color:#1a0e00;
    box-shadow:0 6px 16px -6px rgba(255,138,31,.7);}
  .btn-orange:hover{filter:brightness(1.08);transform:translateY(-1px);box-shadow:0 10px 20px -8px rgba(255,138,31,.8);}
  .btn-red,.btn-green,.btn-cyan,.btn-amber{background:transparent;padding:6px 12px;font-size:12px;}
  .btn-red{border-color:rgba(248,113,113,.55);color:var(--red);}
  .btn-red:hover{background:rgba(248,113,113,.14);border-color:var(--red);}
  .btn-green{border-color:rgba(52,211,153,.55);color:var(--green);}
  .btn-green:hover{background:rgba(52,211,153,.14);border-color:var(--green);}
  .btn-cyan{border-color:rgba(56,213,245,.55);color:var(--cyan);}
  .btn-cyan:hover{background:rgba(56,213,245,.14);border-color:var(--cyan);}
  .btn-amber{border-color:rgba(251,191,36,.55);color:var(--amber);}
  .btn-amber:hover{background:rgba(251,191,36,.14);border-color:var(--amber);}
  .btn:disabled{opacity:.5;cursor:not-allowed;transform:none;}

  /* ===== Tables ===== */
  .table-wrap{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);overflow:hidden;margin-bottom:24px;
    box-shadow:var(--shadow);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);}
  table{width:100%;border-collapse:collapse;}
  thead{background:var(--thead);}
  th{padding:13px 16px;font-size:11px;text-transform:uppercase;letter-spacing:1.1px;color:var(--sub);text-align:left;font-weight:700;white-space:nowrap;}
  td{padding:13px 16px;border-top:1px solid var(--line);font-size:13.5px;vertical-align:middle;}
  tbody tr{transition:background .15s;}
  tbody tr:hover td{background:rgba(255,138,31,.07);}
  tbody tr:nth-child(even) td{background:var(--surface-2);}
  .mono{font-family:'Roboto Mono',monospace;font-size:12.5px;color:var(--orange);}
  .actions{display:flex;gap:8px;}

  /* ===== Status pills ===== */
  .status{display:inline-flex;align-items:center;gap:6px;padding:3px 11px;border-radius:999px;font-size:12px;font-weight:600;white-space:nowrap;border:1px solid transparent;}
  .status::before{content:'';width:6px;height:6px;border-radius:50%;background:currentColor;box-shadow:0 0 8px currentColor;}
  .status-active{color:var(--green);background:rgba(52,211,153,.10);border-color:rgba(52,211,153,.25);}
  .status-expired{color:var(--red);background:rgba(248,113,113,.10);border-color:rgba(248,113,113,.25);}
  .status-warn{color:var(--amber);background:rgba(251,191,36,.10);border-color:rgba(251,191,36,.25);}
  .status-online{color:var(--green);background:rgba(52,211,153,.10);border-color:rgba(52,211,153,.25);}
  .status-offline{color:var(--sub);background:rgba(154,167,189,.08);border-color:rgba(154,167,189,.18);}
  .status-offline::before{box-shadow:none;opacity:.6;}

  /* ===== Upload ===== */
  .drop-zone{border:2px dashed var(--line-strong);border-radius:var(--radius);padding:48px;text-align:center;
    cursor:pointer;transition:all .2s;margin-bottom:16px;background:var(--surface-2);}
  .drop-zone:hover,.drop-zone.drag-over{border-color:var(--orange);background:rgba(255,138,31,.07);}
  .drop-zone-icon{font-size:44px;margin-bottom:12px;}
  .drop-zone-text{color:var(--sub);font-size:15px;line-height:1.8;}
  .drop-zone-text strong{color:var(--orange);}
  .upload-progress{display:none;margin-top:16px;}
  .progress-bar-wrap{background:rgba(255,255,255,.07);border-radius:999px;height:8px;overflow:hidden;margin-top:8px;}
  .progress-bar-fill{height:100%;background:linear-gradient(90deg,var(--orange),var(--cyan));transition:width .3s;width:0%;border-radius:999px;}
  .file-url-box{background:rgba(56,213,245,.06);border:1px solid rgba(56,213,245,.4);border-radius:var(--radius-sm);
    padding:12px 16px;font-family:'Roboto Mono',monospace;font-size:12px;color:var(--cyan);
    word-break:break-all;display:none;margin-top:12px;cursor:pointer;}

  /* ===== Modal / toast ===== */
  .modal-overlay{display:none;position:fixed;inset:0;background:var(--modal-ov);
    backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);z-index:200;align-items:center;justify-content:center;}
  .modal-overlay.active{display:flex;animation:tn-fade .2s ease both;}
  .modal{background:var(--modal-bg);border:1px solid var(--line-strong);border-radius:18px;padding:30px;width:380px;
    box-shadow:0 30px 70px -20px rgba(0,0,0,.8);}
  .modal-title{font-size:15px;font-weight:700;color:var(--orange);margin-bottom:20px;letter-spacing:1px;text-transform:uppercase;}
  .modal-btns{display:flex;gap:10px;margin-top:22px;}
  .btn-cancel{flex:1;padding:10px;border-radius:var(--radius-sm);background:transparent;
    border:1px solid var(--line-strong);color:var(--sub);cursor:pointer;transition:all .15s;
    font-family:'Be Vietnam Pro',sans-serif;font-size:13px;font-weight:600;}
  .btn-cancel:hover{color:var(--text);border-color:var(--sub);background:var(--hover-soft);}
  .btn-confirm{flex:1;padding:10px;border-radius:var(--radius-sm);background:linear-gradient(135deg,var(--orange),var(--orange2));
    border:none;color:#1a0e00;cursor:pointer;font-family:'Be Vietnam Pro',sans-serif;font-size:13px;font-weight:700;
    box-shadow:0 6px 16px -6px rgba(255,138,31,.7);transition:filter .15s,transform .15s;}
  .btn-confirm:hover{filter:brightness(1.08);transform:translateY(-1px);}
  .toast{position:fixed;bottom:24px;right:24px;background:var(--toast-bg);border:1px solid var(--line-strong);
    border-left-width:4px;border-radius:var(--radius-sm);padding:14px 20px;font-size:14px;font-weight:500;
    box-shadow:var(--shadow);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);
    transform:translateY(80px);opacity:0;transition:all .3s;z-index:300;max-width:min(420px,calc(100vw - 48px));}
  .toast.show{transform:translateY(0);opacity:1;}
  .toast.success{border-color:rgba(52,211,153,.5);border-left-color:var(--green);color:var(--green);}
  .toast.error{border-color:rgba(248,113,113,.5);border-left-color:var(--red);color:var(--red);}

  /* ===== Settings / payments ===== */
  .settings-grid{display:grid;grid-template-columns:1fr 1fr;gap:20px;}
  .payment-config-grid{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(260px,.75fr);gap:16px;align-items:stretch;margin-bottom:24px;}
  .payment-config-grid .card-box{margin-bottom:0;}
  .revenue-card{display:flex;flex-direction:column;justify-content:space-between;min-height:172px;}
  .revenue-total{font-family:'Roboto Mono',monospace;font-size:32px;font-weight:700;color:var(--green);margin-top:14px;
    text-shadow:0 0 28px rgba(52,211,153,.35);}
  .setting-item{background:var(--surface-2);border:1px solid var(--line);border-radius:var(--radius);padding:20px;}
  .setting-desc{font-size:13px;color:var(--sub);margin-bottom:16px;line-height:1.6;}
  .api-preview{background:var(--api-bg);border:1px solid var(--line);border-radius:var(--radius-sm);
    padding:12px 16px;font-family:'Roboto Mono',monospace;font-size:12px;color:var(--cyan);
    margin-top:12px;line-height:1.8;}

  @media(max-width:1100px){
    .stats{grid-template-columns:repeat(2,minmax(0,1fr));}
    .settings-grid{grid-template-columns:1fr;}
  }
  @media(prefers-reduced-motion:reduce){
    *{animation:none!important;transition:none!important;scroll-behavior:auto!important;}
  }
  @media(max-width:1100px){
    .ver-grid{grid-template-columns:1fr;}
    .status-box{grid-template-columns:repeat(2,minmax(0,1fr));}
  }
  @media(max-width:768px){
    .logo .logo-text small{display:none;}
    .logo .logo-mark{width:32px;height:32px;font-size:13px;border-radius:10px;}
    .logo .logo-text{font-size:15px;}
    .theme-toggle{width:34px;height:34px;font-size:15px;}
    .logout-tab{padding:7px 9px!important;}
    .stat-card .stat-ico{width:28px;height:28px;font-size:14px;right:10px;top:10px;border-radius:9px;}
    .stat-card .stat-hint{display:none;}
    .section-header{flex-wrap:wrap;}
    .list-tools{width:100%;}
    .search-box{flex:1 1 100%;order:3;}
    .search-box input{width:100%;}
    html,body{overflow-x:hidden;}
    .header{height:auto;min-height:92px;padding:10px 12px 8px;display:flex;flex-wrap:wrap;align-items:flex-start;gap:0;overflow:visible;white-space:normal;}
    .header>div:first-child{display:block!important;flex:1 1 100%;width:100%;min-width:0;}
    .logo{font-size:16px;padding-right:128px;line-height:24px;}
    .logo span{font-size:10px;}
    .nav-tabs{display:flex;max-width:100%;margin:8px 0 0;gap:6px;overflow-x:auto;overflow-y:hidden;padding:4px;scrollbar-width:thin;}
    .nav-tab{flex:0 0 auto;padding:8px 12px;font-size:12px;letter-spacing:.5px;}
    .header-right{position:absolute;top:10px;right:12px;min-width:0;gap:6px;}
    .logout-tab{padding:7px 10px;font-size:11px;}
    .badge{font-size:10px;padding:4px 8px;}
    .main{width:100%;max-width:none;padding:18px 12px 40px;overflow:hidden;}
    .stats{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;}
    .stat-card{padding:16px 14px;min-width:0;}
    .stat-label{font-size:10px;}
    .stat-num{font-size:28px;}
    .card-box{padding:18px 14px;border-radius:12px;}
    .form-grid{grid-template-columns:1fr!important;gap:12px;}
    .perm-row{grid-template-columns:1fr;gap:10px;}
    .perm-row[style]{grid-template-columns:1fr!important;}
    .perm-box{padding:12px;overflow:hidden;}
    .perm-row>*{min-width:0;}
    .perm-text{min-height:82px;}
    .btn{width:100%;text-align:center;}
    .table-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch;}
    table{min-width:980px;}
    th,td{padding:12px 10px;font-size:12px;}
    .actions{gap:6px;flex-wrap:nowrap;}
    .settings-grid{grid-template-columns:1fr;}
    .payment-config-grid{grid-template-columns:1fr;}
    .modal{width:calc(100vw - 28px);padding:22px;}
    .toast{left:12px;right:12px;bottom:12px;max-width:none;}
  }
  @media(max-width:420px){
    .main{padding:14px 8px 32px;}
    .stats{gap:10px;}
    .stat-card{padding:14px 12px;}
    .card-box{padding:16px 12px;}
    .form-input{font-size:13px;padding:10px 12px;}
    .section-title{font-size:11px;}
  }
</style>
</head>
<body>
<div class="header">
  <div style="display:flex;align-items:center;flex-wrap:nowrap;gap:8px">
    <div class="logo"><span class="logo-mark">TN</span><span class="logo-text">TNDragon<small>Admin Console</small></span></div>
    <div class="nav-tabs">
      <div class="nav-tab active" id="tab-btn-licenses" onclick="switchTab('licenses',this)">🔑 LICENSE</div>
      <div class="nav-tab" id="tab-btn-payments" onclick="switchTab('payments',this)">💳 QUẢN LÝ PAY</div>
      <div class="nav-tab" id="tab-btn-license-bug" onclick="switchTab('license-bug',this)">🔑 LICENSE-BUG</div>
      <div class="nav-tab" id="tab-btn-account-callboss" onclick="switchTab('account-callboss',this)">👤 ACCOUNT-CALLBOSS</div>
      <div class="nav-tab" id="tab-btn-room-info" onclick="switchTab('room-info',this)">🏠 SỐ PHÒNG</div>
      <div class="nav-tab" id="tab-btn-settings" onclick="switchTab('settings',this)">⚙ SETTINGS</div>
    </div>
  </div>
  <div class="header-right">
    <button type="button" class="theme-toggle" id="theme-toggle" title="Đổi giao diện sáng / tối" onclick="toggleTheme()">&#9728;</button>
    <a class="nav-tab logout-tab" href="/logout" style="text-decoration:none;white-space:nowrap">↪ ĐĂNG XUẤT</a>
  </div>
</div>
<div class="main">
  <div class="tab-page active" id="tab-licenses">
    <div class="stats">
      <div class="stat-card s-total clickable active" data-filter="all" tabindex="0" role="button" onclick="setLicenseFilter('all')"><span class="stat-ico">&#128273;</span><div class="stat-label">Tổng License</div><div class="stat-num" id="stat-total">0</div><div class="stat-hint">Hiện tất cả</div></div>
      <div class="stat-card s-expired clickable" data-filter="expired" tabindex="0" role="button" onclick="setLicenseFilter('expired')"><span class="stat-ico">&#9940;</span><div class="stat-label">Hết Hạn</div><div class="stat-num" id="stat-expired">0</div><div class="stat-hint">Bấm để lọc</div></div>
      <div class="stat-card s-warn clickable" data-filter="warn" tabindex="0" role="button" onclick="setLicenseFilter('warn')"><span class="stat-ico">&#9203;</span><div class="stat-label">Sắp Hết Hạn</div><div class="stat-num" id="stat-warn">0</div><div class="stat-hint">Bấm để lọc (≤ 7 ngày)</div></div>
      <div class="stat-card s-online clickable" data-filter="online" tabindex="0" role="button" onclick="setLicenseFilter('online')"><span class="stat-ico">&#128994;</span><div class="stat-label">Online</div><div class="stat-num" id="stat-online">0</div><div class="stat-hint">Bấm để lọc</div></div>
    </div>
    <div class="card-box">
      <div class="section-title" style="margin-bottom:16px">Thêm License Mới</div>
      <div class="form-grid">
        <div class="form-group"><label class="form-label">Tên</label>
          <input class="form-input" id="inp-name" placeholder="Nguyen Van A"/></div>
        <div class="form-group"><label class="form-label">Machine ID</label>
          <input class="form-input" id="inp-mid" placeholder="GodZoneForce"/></div>
        <div class="form-group"><label class="form-label">Ngày hết hạn</label>
          <input class="form-input" id="inp-expire" type="date"/></div>
        <button class="btn btn-orange" onclick="addLicense()">+ THÊM</button>
      </div>
      <div class="perm-box">
        <div class="perm-note">Phân quyền thử cho Gọi Boss / Xả Thẻ theo đúng cặp chế độ + tùy chọn. Không thêm quyền nào = không khóa quyền.</div>
        <label style="display:inline-flex;align-items:center;gap:8px;margin:0 0 12px;color:var(--text);font-size:13px">
          <input type="checkbox" id="allow-change-card"/> Cho phép Đổi Thẻ
        </label>
        <div class="perm-row">
          <div class="form-group"><label class="form-label">Chế Độ</label><select class="form-input" id="perm-mode"><option>Tất cả</option><option>Gọi Boss</option><option>Bắn Boss</option><option>Treo Zombie</option><option>Treo GP</option><option>Farm Thẻ</option><option>Xả Thẻ</option><option>Treo 20 Phút</option><option>Treo 60 Phút</option><option>Chạy Theo</option></select></div>
          <div class="form-group"><label class="form-label">Tuỳ Chọn</label><select class="form-input" id="perm-option"><option>Tất cả</option><option>Không chọn</option><option>RZ2 Thần Chết</option><option>RZ2 Lùm Tre Mid</option><option>RZ2 Nước</option><option>RZ2 Khỉ Đá</option><option>RZ4 Glacial Beast</option><option>RZ4 Gấu</option><option>RZ4 Hang Cáo</option><option>RZ3 Gấu</option><option>RZ3 Hang Gargoyle</option></select></div>
          <div class="form-group"><label class="form-label">Cặp Đã Chọn</label><textarea class="form-input perm-text" id="permission-selected" readonly placeholder="Chưa thêm quyền nào"></textarea></div>
          <button type="button" class="btn btn-cyan" style="height:39px" id="btn-add-permission" onclick="addPermissionCombo()">+ QUYỀN</button>
          <button type="button" class="btn btn-red" style="height:39px" id="btn-clear-permission" onclick="clearAllowedCombos()">XÓA</button>
        </div>
      </div>
    </div>
    <div class="section-header">
      <div class="section-title">Danh Sách License</div>
      <div class="list-tools">
        <span class="filter-chip" id="filter-chip"><span id="filter-chip-text"></span><button type="button" title="Xóa lọc" onclick="setLicenseFilter('all')">&times;</button></span>
        <div class="search-box"><input class="form-input" id="license-search" placeholder="Tìm tên / Machine ID..." oninput="setLicenseQuery(this.value)"/></div>
        <span style="font-size:12px;color:var(--sub)" id="total-count">0 license</span>
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>#</th><th>Tên</th><th>Machine ID</th><th>Phiên bản</th><th>Hết Hạn</th><th>Còn Lại</th><th>Quyền</th><th>Online</th><th>Trạng Thái</th><th>Hành Động</th></tr></thead>
        <tbody id="license-tbody"><tr><td colspan="10" style="text-align:center;color:var(--sub);padding:40px">Đang tải...</td></tr></tbody>
      </table>
    </div>
  </div>
  <div class="tab-page" id="tab-payments">
    <div class="stats">
      <div class="stat-card s-total"><div class="stat-label">SePay đã dùng</div><div class="stat-num" id="pay-sepay-used">0/50</div></div>
      <div class="stat-card s-active"><div class="stat-label">SePay còn lại</div><div class="stat-num" id="pay-sepay-left">50</div></div>
      <div class="stat-card s-warn"><div class="stat-label">Tổng thành công</div><div class="stat-num" id="pay-total-success">0</div></div>
      <div class="stat-card s-expired"><div class="stat-label">Cổng thanh toán</div><div class="stat-num" id="pay-active-gateway-display" style="font-size:22px">SePay</div></div>
    </div>
    <div class="payment-config-grid">
      <div class="card-box">
        <div class="section-title" style="margin-bottom:16px">⚙ Quản Lý Cổng Thanh Toán</div>
        <div class="form-grid" style="grid-template-columns:1fr 1fr auto">
          <div class="form-group"><label class="form-label">Hạn mức SePay/tháng</label>
            <input class="form-input" id="pay-limit-sepay" type="number" min="0" placeholder="0 = không giới hạn"/></div>
          <div class="form-group"><label class="form-label">Bù lượt cũ tháng này</label>
            <input class="form-input" id="pay-usage-adjustment" type="number" min="0" placeholder="Ví dụ: 11"/></div>
          <button class="btn btn-orange" onclick="savePaymentConfig()">💾 LƯU PAY</button>
        </div>
        <div class="setting-desc" id="pay-config-status" style="margin-top:12px">Đang tải cấu hình thanh toán...</div>
      </div>
      <div class="card-box revenue-card">
        <div>
          <div class="section-title" style="margin-bottom:12px">💰 Tổng Doanh Thu</div>
          <label class="form-label" for="pay-revenue-month">Bộ lọc tháng</label>
          <div style="display:flex;gap:8px;align-items:center">
            <input class="form-input" id="pay-revenue-month" type="month" onchange="updateRevenueSummary()"/>
            <button class="btn btn-cyan" type="button" onclick="showAllRevenue()" style="white-space:nowrap">Tất cả</button>
          </div>
          <div class="revenue-total" id="pay-revenue-total">0 đ</div>
        </div>
        <div class="setting-desc" id="pay-revenue-detail">0 giao dịch đã thanh toán</div>
      </div>
    </div>
    <div class="section-header">
      <div class="section-title">Lịch Sử Giao Dịch</div>
      <span style="font-size:12px;color:var(--sub)" id="payment-total-count">0 giao dịch</span>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Mã đơn</th><th>Tên người dùng</th><th>Machine ID</th><th>Số tiền</th><th>Số ngày</th><th>Nội dung</th><th>Trạng thái</th><th>Tạo lúc</th><th>Thanh toán lúc</th><th>Hành động</th></tr></thead>
        <tbody id="payment-tbody"><tr><td colspan="10" style="text-align:center;color:var(--sub);padding:40px">Đang tải...</td></tr></tbody>
      </table>
    </div>
  </div>
  <div class="tab-page" id="tab-license-bug">
    <div class="card-box">
      <div class="section-title" style="margin-bottom:16px">Thêm License BugDT</div>
      <div class="form-grid" style="grid-template-columns:1fr 1.4fr auto auto">
        <div class="form-group"><label class="form-label">Tên</label>
          <input class="form-input" id="bug-inp-name" placeholder="Nguyen Van A"/></div>
        <div class="form-group"><label class="form-label">Machine ID</label>
          <input class="form-input" id="bug-inp-mid" placeholder="TNDRAGON-..."/></div>
        <div class="form-group"><label class="form-label">Trạng thái</label>
          <select class="form-input" id="bug-inp-active"><option value="true">Kích hoạt</option><option value="false">Tắt</option></select></div>
        <button class="btn btn-orange" onclick="addBugLicense()">+ THÊM</button>
      </div>
    </div>
    <div class="section-header">
      <div class="section-title">Danh Sách License BugDT</div>
      <span style="font-size:12px;color:var(--sub)" id="bug-total-count">0 license</span>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>#</th><th>Tên</th><th>Machine ID</th><th>Trạng Thái</th><th>Ngày Tạo</th><th>Hành Động</th></tr></thead>
        <tbody id="bug-license-tbody"><tr><td colspan="6" style="text-align:center;color:var(--sub);padding:40px">Đang tải...</td></tr></tbody>
      </table>
    </div>
  </div>
  <div class="tab-page" id="tab-account-callboss">
    <div class="card-box">
      <div class="section-title" style="margin-bottom:16px">Thêm Account CallBossNet</div>
      <div class="form-grid" style="grid-template-columns:1fr 1fr 1fr auto auto auto auto">
        <div class="form-group"><label class="form-label">Tên hiển thị</label>
          <input class="form-input" id="callboss-inp-name" placeholder="Thành Nhân"/></div>
        <div class="form-group"><label class="form-label">Tài khoản</label>
          <input class="form-input" id="callboss-inp-user" placeholder="admin"/></div>
        <div class="form-group"><label class="form-label">Mật khẩu</label>
          <input class="form-input" id="callboss-inp-pass" placeholder="admin"/></div>
        <div class="form-group"><label class="form-label">Quyền</label>
          <select class="form-input" id="callboss-inp-permission"><option value="AUTO">AUTO</option><option value="CALLBOSS">CALLBOSS</option></select></div>
        <div class="form-group"><label class="form-label">Hết hạn</label>
          <input class="form-input" id="callboss-inp-expires" type="date"/></div>
        <div class="form-group"><label class="form-label">Trạng thái</label>
          <select class="form-input" id="callboss-inp-active"><option value="true">Kích hoạt</option><option value="false">Tắt</option></select></div>
        <button class="btn btn-orange" onclick="addCallbossAccount()">+ THÊM</button>
      </div>
    </div>
    <div class="section-header">
      <div class="section-title">Danh Sách Account CallBossNet</div>
      <span style="font-size:12px;color:var(--sub)" id="callboss-total-count">0 account</span>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>#</th><th>Tên</th><th>Tài Khoản</th><th>Mật Khẩu</th><th>Quyền</th><th>Hết Hạn</th><th>Online</th><th>Trạng Thái</th><th>Ngày Tạo</th><th>Hành Động</th></tr></thead>
        <tbody id="callboss-account-tbody"><tr><td colspan="10" style="text-align:center;color:var(--sub);padding:40px">Đang tải...</td></tr></tbody>
      </table>
    </div>
  </div>
  <div class="tab-page" id="tab-room-info">
    <div class="section-header">
      <div class="section-title">Số Phòng Auto Đang Gửi</div>
      <div style="display:flex;align-items:center;gap:10px">
        <span style="font-size:12px;color:var(--sub)" id="room-info-total-count">0 máy</span>
        <button class="btn btn-orange" style="padding:6px 16px;font-size:12px" onclick="loadRoomInfo()">⟳ Refresh</button>
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>#</th><th>Tên</th><th>Machine ID</th><th>Chế Độ</th><th>Tự do</th><th>Kênh</th><th>Phòng</th><th>Mật Khẩu</th><th>Trạng Thái</th><th>Cập Nhật</th></tr></thead>
        <tbody id="room-info-tbody"><tr><td colspan="10" style="text-align:center;color:var(--sub);padding:40px">Đang tải...</td></tr></tbody>
      </table>
    </div>
  </div>
  <div class="tab-page" id="tab-files">
    <div class="card-box">
      <div class="section-title" style="margin-bottom:16px">📦 Upload File ZIP</div>
      <div class="drop-zone" id="drop-zone" onclick="document.getElementById('file-input').click()">
        <div class="drop-zone-icon">📦</div>
        <div class="drop-zone-text">Kéo thả file <strong>.ZIP</strong> vào đây<br>hoặc <strong>click để chọn file</strong></div>
        <input type="file" id="file-input" accept=".zip" style="display:none" onchange="uploadFile(this.files[0])">
      </div>
      <div class="upload-progress" id="upload-progress">
        <div style="font-size:13px;color:var(--sub)" id="upload-status">Đang upload...</div>
        <div class="progress-bar-wrap"><div class="progress-bar-fill" id="progress-fill"></div></div>
      </div>
      <div class="file-url-box" id="file-url-box" onclick="copyUrlBox()" title="Click để copy URL"></div>
    </div>
    <div class="section-header">
      <div class="section-title">Danh Sách File</div>
      <button class="btn btn-orange" style="padding:6px 16px;font-size:12px" onclick="loadFiles()">⟳ Refresh</button>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>#</th><th>Tên File</th><th>Dung Lượng</th><th>Upload Lúc</th><th>Download URL</th><th>Hành Động</th></tr></thead>
        <tbody id="files-tbody"><tr><td colspan="6" style="text-align:center;color:var(--sub);padding:40px">Chưa có file nào</td></tr></tbody>
      </table>
    </div>
  </div>
  <div class="tab-page" id="tab-settings">
    <div class="card-box">
      <div class="section-title" style="margin-bottom:20px">⚙ Cấu Hình Hệ Thống</div>
      <div class="settings-grid">
        <div class="setting-item">
          <div class="section-title" style="margin-bottom:8px">📣 Chia Sẻ Zalo</div>
          <div class="setting-desc">Cho phép gửi thông báo ID mode Xả Thẻ đến nhóm Zalo.</div>
          <label style="display:flex;align-items:center;gap:10px;margin-top:16px;font-weight:700;color:var(--text)">
            <input type="checkbox" id="inp-zalo-share-room" style="width:18px;height:18px;accent-color:var(--orange)" />
            Bật Share ID Xả Thẻ
          </label>
          <button class="btn btn-orange" style="margin-top:12px;width:100%" onclick="saveZaloShareRoom()">💾 LƯU CẤU HÌNH ZALO</button>
        </div>
        <div class="setting-item">
          <div class="section-title" style="margin-bottom:8px">🏠 Tên Phòng</div>
          <div class="setting-desc">Tên phòng chung trả về khi client gọi <code style="color:var(--orange)">/check-key</code>.</div>
          <div class="form-group">
            <label class="form-label">Tên Phòng</label>
            <input class="form-input" id="inp-room-name" placeholder="Phòng 101 / Studio A / ..."/>
          </div>
          <button class="btn btn-orange" style="margin-top:12px;width:100%" onclick="saveRoomName()">💾 LƯU TÊN PHÒNG</button>
          <div class="api-preview">
            <div style="color:var(--sub);font-size:11px;margin-bottom:4px">▸ Response /check-key (UTC+7)</div>
            {<br>
            &nbsp;&nbsp;"name": "Nguyen Van A",<br>
            &nbsp;&nbsp;"room_name": "<span id="preview-room" style="color:var(--green)">...</span>",<br>
            &nbsp;&nbsp;"expire_in_days": 25.6,<br>
            &nbsp;&nbsp;"expires_at": "2026-07-05T23:59:59"<br>
            }
          </div>
        </div>
        <div class="setting-item setting-wide">
          <div class="section-title" style="margin-bottom:8px">📦 Phiên Bản &amp; Cập Nhật</div>
          <div class="setting-desc">Phiên bản mới nhất mà client sẽ đối chiếu khi mở app. Hiệu lực ngay, không cần restart.</div>
          <div class="ver-grid">
            <div class="ver-col">
              <div class="form-group">
                <label class="form-label">Phiên bản hiện tại</label>
                <input class="form-input" id="inp-version" placeholder="1.1" />
              </div>
              <div class="form-group">
                <label class="form-label">Phiên bản Updater</label>
                <input class="form-input" id="inp-updater-version" placeholder="1.1" />
              </div>
            </div>
            <div class="form-group ver-notes">
              <label class="form-label">Nội dung bản cập nhật</label>
              <textarea class="form-input" id="inp-release-notes" rows="5" placeholder="Ví dụ: Thêm Gargoyle, sửa lỗi di chuyển..." style="resize:vertical;flex:1"></textarea>
            </div>
          </div>
          <button class="btn btn-orange" style="margin-top:14px;width:100%" onclick="saveVersion()">💾 LƯU PHIÊN BẢN</button>
          <div class="status-box">
            <div class="status-cell"><span class="status-k">Tên phòng</span><span id="current-room-display" style="color:var(--cyan)">...</span></div>
            <div class="status-cell"><span class="status-k">Phiên bản</span><span id="current-version-display" style="color:var(--cyan)">...</span></div>
            <div class="status-cell"><span class="status-k">Múi giờ</span><span style="color:var(--green)">UTC+7</span></div>
            <div class="status-cell"><span class="status-k">Lưu tại</span><span style="color:var(--orange)">config.json · phienban.json</span></div>
          </div>
        </div>
      </div>
    </div>
  </div>
</div>
<div class="modal-overlay" id="modal-extend">
  <div class="modal">
    <div class="modal-title">⏱ GIA HẠN LICENSE</div>
    <div class="form-group">
      <label class="form-label">Số ngày gia hạn</label>
      <input class="form-input" id="extend-days" type="number" value="30" min="1" max="365"/>
    </div>
    <div style="font-size:12px;color:var(--sub);margin-top:8px" id="extend-info"></div>
    <div class="modal-btns">
      <button class="btn-cancel" onclick="closeModal()">Hủy</button>
      <button class="btn-confirm" onclick="confirmExtend()">Gia Hạn</button>
    </div>
  </div>
</div>
<div class="modal-overlay" id="modal-edit-license">
  <div class="modal">
    <div class="modal-title">✏️ SỬA THÔNG TIN LICENSE</div>
    <div class="form-group">
      <label class="form-label">Tên khách</label>
      <input class="form-input" id="edit-lic-name" type="text"/>
    </div>
    <div class="form-group">
      <label class="form-label">Machine ID</label>
      <input class="form-input" id="edit-lic-mid" type="text" style="font-family:Roboto Mono,monospace"/>
    </div>
    <div class="form-group">
      <label class="form-label">Ngày hết hạn</label>
      <input class="form-input" id="edit-lic-expire" type="date"/>
    </div>
    <div class="modal-btns">
      <button class="btn-cancel" onclick="closeEditLicense()">Hủy</button>
      <button class="btn-confirm" onclick="saveEditLicense()">Lưu</button>
    </div>
  </div>
</div>
<div class="modal-overlay" id="modal-permissions">
  <div class="modal" style="width:720px">
    <div class="modal-title">🔐 SỬA QUYỀN</div>
    <div style="font-size:12px;color:var(--sub);margin-bottom:12px" id="perm-edit-info"></div>
    <label style="display:inline-flex;align-items:center;gap:8px;margin:0 0 12px;color:var(--text);font-size:13px">
      <input type="checkbox" id="edit-allow-change-card"/> Cho phép Đổi Thẻ
    </label>
    <div class="perm-row" style="grid-template-columns:1fr 1fr 1.6fr auto auto">
      <div class="form-group"><label class="form-label">Chế Độ</label><select class="form-input" id="edit-perm-mode"></select></div>
      <div class="form-group"><label class="form-label">Tuỳ Chọn</label><select class="form-input" id="edit-perm-option"></select></div>
      <div class="form-group"><label class="form-label">Cặp Đã Chọn</label><textarea class="form-input perm-text" id="edit-permission-selected" readonly placeholder="Chưa thêm quyền nào"></textarea></div>
      <button type="button" class="btn btn-cyan" style="height:39px" onclick="addEditPermissionCombo()">+ QUYỀN</button>
      <button type="button" class="btn btn-red" style="height:39px" onclick="clearEditPermissionCombos()">XÓA</button>
    </div>
    <div class="modal-btns">
      <button class="btn-cancel" onclick="closePermissionsModal()">Hủy</button>
      <button class="btn-confirm" onclick="savePermissions()">Lưu Quyền</button>
    </div>
  </div>
</div>
<div class="toast" id="toast"></div>
<script>
window.INITIAL_LICENSES = {{ initial_licenses|tojson }};
let currentExtendId = null;
let currentPermissionId = null;
let editPermissionCombos = [];
const PERMISSION_MODES = ['Tất cả','Gọi Boss','Bắn Boss','Treo Zombie','Treo GP','Farm Thẻ','Xả Thẻ','Treo 20 Phút','Treo 60 Phút','Chạy Theo'];
const PERMISSION_OPTIONS = ['Tất cả','Không chọn','RZ2 Thần Chết','RZ2 Lùm Tre Mid','RZ2 Nước','RZ2 Khỉ Đá','RZ4 Glacial Beast','RZ4 Gấu','RZ4 Hang Cáo','RZ3 Gấu','RZ3 Hang Gargoyle'];
let selectedPermissionCombos = [];
function renderPermissionPicker(){
  const modeSel=document.getElementById('perm-mode');
  const optionSel=document.getElementById('perm-option');
  if(!modeSel||!optionSel)return;
  fillPermissionSelects('perm-mode','perm-option');
  renderSelectedPermissionCombos();
}
function comboExists(mode, option){return selectedPermissionCombos.some(c=>c.mode===mode&&c.option===option);}
function addPermissionCombo(){
  const mode=document.getElementById('perm-mode').value;
  const option=document.getElementById('perm-option').value;
  if(comboExists(mode, option)){
    renderSelectedPermissionCombos();
    if(typeof showToast === 'function') showToast('Cặp quyền đã có','error');
    return;
  }
  selectedPermissionCombos.push({mode, option});
  renderSelectedPermissionCombos();
  if(typeof showToast === 'function') showToast('Đã thêm quyền: '+mode+' + '+option,'success');
}
function removePermissionCombo(index){selectedPermissionCombos.splice(index,1);renderSelectedPermissionCombos();}
function renderSelectedPermissionCombos(){
  const box=document.getElementById('permission-selected');
  if(!box)return;
  const text = selectedPermissionCombos.map(c=>c.mode === 'Tất cả' && c.option === 'Tất cả' ? 'Tất cả' : (c.option === 'Không chọn' ? c.mode : `${c.mode} + ${c.option}`)).join('\\n');
  box.value = text;
  box.textContent = text;
}
function collectAllowedCombos(){return selectedPermissionCombos.slice();}
function clearAllowedCombos(){selectedPermissionCombos=[];renderSelectedPermissionCombos();}
function fillPermissionSelects(modeId, optionId){
  const modeSel=document.getElementById(modeId);
  const optionSel=document.getElementById(optionId);
  if(!modeSel||!optionSel)return;
  modeSel.innerHTML=PERMISSION_MODES.map(v=>`<option value="${v}">${v}</option>`).join('');
  optionSel.innerHTML=PERMISSION_OPTIONS.map(v=>`<option value="${v}">${v}</option>`).join('');
}
function renderEditPermissionCombos(){
  const box=document.getElementById('edit-permission-selected');
  if(!box)return;
  const text = editPermissionCombos.map(c=>c.mode === 'Tất cả' && c.option === 'Tất cả' ? 'Tất cả' : (c.option === 'Không chọn' ? c.mode : `${c.mode} + ${c.option}`)).join('\\n');
  box.value = text;
  box.textContent = text;
}
function editComboExists(mode, option){return editPermissionCombos.some(c=>c.mode===mode&&c.option===option);}
function addEditPermissionCombo(){
  const mode=document.getElementById('edit-perm-mode').value;
  const option=document.getElementById('edit-perm-option').value;
  if(editComboExists(mode, option)){showToast('Cặp quyền đã có','error');return;}
  editPermissionCombos.push({mode, option});
  renderEditPermissionCombos();
}
function clearEditPermissionCombos(){editPermissionCombos=[];renderEditPermissionCombos();}
function openPermissions(mid, name, encodedPerms){
  currentPermissionId = mid;
  let perms = {allowed_combos: []};
  try { perms = JSON.parse(decodeURIComponent(encodedPerms || '')); } catch(e) {}
  editPermissionCombos = Array.isArray(perms.allowed_combos) ? perms.allowed_combos.slice() : [];
  document.getElementById('edit-allow-change-card').checked = perms.allow_change_card === true;
  fillPermissionSelects('edit-perm-mode','edit-perm-option');
  renderEditPermissionCombos();
  document.getElementById('perm-edit-info').textContent = 'Machine ID: '+mid+' · '+name;
  document.getElementById('modal-permissions').classList.add('active');
}
function closePermissionsModal(){document.getElementById('modal-permissions').classList.remove('active');currentPermissionId=null;}
async function savePermissions(){
  if(!currentPermissionId)return;
  const allowChangeCard=document.getElementById('edit-allow-change-card').checked;
  const res=await fetch('/licenses/'+currentPermissionId+'/permissions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({permissions:{allow_change_card:allowChangeCard,allowed_combos:editPermissionCombos}})});
  const data=await res.json();
  if(res.ok){showToast('✓ Đã lưu quyền','success');closePermissionsModal();loadLicenses();}
  else showToast('❌ '+(data.error||'Lỗi lưu quyền'),'error');
}
function initPermissionButtons(){
  const addBtn=document.getElementById('btn-add-permission');
  const clearBtn=document.getElementById('btn-clear-permission');
  if(addBtn)addBtn.onclick = addPermissionCombo;
  if(clearBtn)clearBtn.onclick = clearAllowedCombos;
}
function initPage(){
  if (Array.isArray(window.INITIAL_LICENSES)) {
    renderLicenseTable(window.INITIAL_LICENSES);
    updateStats(window.INITIAL_LICENSES);
    loadOnline();
  }
  loadLicenses();
  loadBugLicenses();
  loadCallbossAccounts();
  loadRoomInfo();
  loadPayments();
  loadPaymentConfig();
  try { renderPermissionPicker(); initPermissionButtons(); } catch(e) { console.error(e); }
  try { loadConfig(); } catch(e) { console.error(e); }
  setInterval(loadLicenses,30000);
  setInterval(loadRoomInfo,30000);
}
function formatPermissions(l){
  const combos = l.permissions && Array.isArray(l.permissions.allowed_combos) ? l.permissions.allowed_combos : [];
  if(!combos.length)return '<span style="color:var(--sub);font-size:12px">Không khóa</span>';
  return '<div class="perm-badges">'+combos.map(c=>`<span class="perm-badge">${c.mode === 'Tất cả' && c.option === 'Tất cả' ? 'Tất cả' : (c.option === 'Không chọn' ? c.mode : c.mode+' · '+c.option)}</span>`).join('')+'</div>';
}
function formatDateVN(value){
  if(!value)return '-';
  const d=new Date(value);
  if(Number.isNaN(d.getTime()))return value;
  return new Intl.DateTimeFormat('vi-VN',{timeZone:'Asia/Ho_Chi_Minh',day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).format(d);
}
let paymentOrders = [];
function updateRevenueSummary(showAll=false){
  const input = document.getElementById('pay-revenue-month');
  if(!input) return;
  if(!showAll && !input.value) input.value = new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Ho_Chi_Minh',year:'numeric',month:'2-digit'}).format(new Date());
  const month = input.value;
  const paid = paymentOrders.filter(o => o.status === 'paid' && (showAll || String(o.paid_at || o.created_at || '').slice(0,7) === month));
  const total = paid.reduce((sum,o) => sum + Number(o.amount || 0), 0);
  document.getElementById('pay-revenue-total').textContent = total.toLocaleString('vi-VN') + ' đ';
  document.getElementById('pay-revenue-detail').textContent = showAll
    ? paid.length + ' giao dịch đã thanh toán trong tất cả các tháng'
    : paid.length + ' giao dịch đã thanh toán trong tháng ' + month;
}
function showAllRevenue(){
  const input = document.getElementById('pay-revenue-month');
  if(input) input.value = '';
  updateRevenueSummary(true);
}
async function loadPayments(){
  const tbody=document.getElementById("payment-tbody");
  try {
    const res=await fetch("/payment-orders");
    const data=await res.json();
    paymentOrders = Array.isArray(data) ? data : [];
    updateRevenueSummary();
    document.getElementById("payment-total-count").textContent=data.length+" giao dịch";
    if(!data.length){tbody.innerHTML=`<tr><td colspan="10" style="text-align:center;color:var(--sub);padding:40px">Chưa có giao dịch</td></tr>`;return;}
    tbody.innerHTML=data.slice().reverse().map(o=>{
      const status=o.status==="paid" ? `<span class="status status-active">Đã thanh toán</span>` : `<span class="status status-warn">Đang chờ</span>`;
      return `<tr><td class="mono">${o.order_id||""}</td><td>${o.name||"-"}</td><td class="mono">${o.machine_id||""}</td><td>${Number(o.amount||0).toLocaleString("vi-VN")} đ</td><td>${o.days||0}</td><td class="mono">${o.transfer_content||""}</td><td>${status}</td><td>${formatDateVN(o.created_at)}</td><td>${formatDateVN(o.paid_at)}</td><td><button class="btn btn-red" onclick="deletePaymentOrder('${o.order_id||""}')">Xóa</button></td></tr>`;
    }).join("");
  } catch(e) { tbody.innerHTML=`<tr><td colspan="10" style="text-align:center;color:var(--red);padding:40px">Lỗi tải giao dịch: ${e.message}</td></tr>`; }
}
async function loadPaymentConfig(){
  try {
    const res=await fetch('/payment-config');
    const data=await res.json();
    if(!res.ok) throw new Error(data.error||'Không tải được cấu hình Pay');
    document.getElementById('pay-limit-sepay').value=data.limits?.sepay ?? 0;
    const sepay=data.usage?.sepay||{};
    document.getElementById('pay-usage-adjustment').value=sepay.adjustment ?? 0;
    document.getElementById('pay-sepay-used').textContent=(sepay.limit ? sepay.month+'/'+sepay.limit : sepay.month);
    document.getElementById('pay-sepay-left').textContent=(sepay.remaining === null ? '∞' : sepay.remaining);
    document.getElementById('pay-total-success').textContent=sepay.total||0;
    document.getElementById('pay-active-gateway-display').textContent='SePay';
    document.getElementById('pay-config-status').textContent='Đang dùng SePay · Số lượt tính theo tháng '+(data.month||'');
  } catch(e) { document.getElementById('pay-config-status').textContent='Lỗi tải cấu hình Pay: '+e.message; }
}
async function savePaymentConfig(){
  const limits={sepay:parseInt(document.getElementById('pay-limit-sepay').value||'0')};
  const adjustment=parseInt(document.getElementById('pay-usage-adjustment').value||'0');
  if(limits.sepay<0 || adjustment<0){showToast('Hạn mức hoặc số lượt bù không hợp lệ','error');return;}
  const res=await fetch('/payment-config',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({active_gateway:'sepay',limits,adjustment})});
  const data=await res.json();
  if(res.ok){showToast('✓ Đã lưu cấu hình Pay','success');loadPaymentConfig();}
  else showToast('❌ '+(data.error||'Không lưu được Pay'),'error');
}
async function deletePaymentOrder(orderId){
  if(!orderId || !confirm('Xóa giao dịch này?')) return;
  const res=await fetch('/payment-orders/'+encodeURIComponent(orderId),{method:'DELETE'});
  if(res.ok){showToast('✓ Đã xóa giao dịch','success');loadPayments();}
  else showToast('Không xóa được giao dịch','error');
}
function switchTab(tab, el) {
  document.querySelectorAll('.tab-page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-tab').forEach(t => t.classList.remove('active'));
  document.getElementById('tab-' + tab).classList.add('active');
  el.classList.add('active');
  if (tab === 'license-bug') loadBugLicenses();
  if (tab === 'payments') { loadPayments(); loadPaymentConfig(); }
  if (tab === 'account-callboss') loadCallbossAccounts();
  if (tab === 'room-info') loadRoomInfo();
  if (tab === 'settings') loadConfig();
}
const d = new Date(); d.setDate(d.getDate()+30);
document.getElementById('inp-expire').value = d.toISOString().split('T')[0];
async function loadConfig() {
  const res = await fetch('/config');
  const cfg = await res.json();
  const versionRes = await fetch('/version');
  const versionCfg = await versionRes.json();
  const room = cfg.room_name || '';
  const version = versionCfg.version || '';
  const releaseNotes = versionCfg.release_notes || '';
  const updaterVersion = versionCfg.updater_version || '';
  document.getElementById('inp-room-name').value = room;
  const zaloShare = document.getElementById('inp-zalo-share-room');
  if (zaloShare) zaloShare.checked = cfg.zalo_share_room !== false;
  document.getElementById('inp-version').value = version;
  document.getElementById('inp-release-notes').value = releaseNotes;
  document.getElementById('inp-updater-version').value = updaterVersion;
  document.getElementById('preview-room').textContent = room || '(chưa đặt)';
  document.getElementById('current-room-display').textContent = room || '(chưa đặt)';
  document.getElementById('current-version-display').textContent = version || '(chưa đặt)';
  const hdr = document.getElementById('header-room');
  if (hdr) {
    if (room) { hdr.textContent = '🏠 ' + room; hdr.style.display = ''; }
    else hdr.style.display = 'none';
  }
}
async function saveVersion() {
  const version = document.getElementById('inp-version').value.trim();
  const release_notes = document.getElementById('inp-release-notes').value.trim();
  const updater_version = document.getElementById('inp-updater-version').value.trim();
  const res = await fetch('/version', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({version, release_notes, updater_version}) });
  if (res.ok) { showToast('✓ Đã lưu phiên bản', 'success'); loadConfig(); }
  else { const data = await res.json(); showToast('❌ ' + (data.error || 'Lỗi lưu phiên bản'), 'error'); }
}
async function saveRoomName() {
  const room = document.getElementById('inp-room-name').value.trim();
  const res = await fetch('/config', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({room_name: room}) });
  if (res.ok) { showToast('✓ Đã lưu tên phòng', 'success'); loadConfig(); }
  else showToast('❌ Lỗi lưu config', 'error');
}
async function saveZaloShareRoom() {
  const enabled = document.getElementById('inp-zalo-share-room').checked;
  const res = await fetch('/config', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({zalo_share_room: enabled}) });
  if (res.ok) { showToast('✓ Đã lưu cấu hình Zalo', 'success'); loadConfig(); }
  else showToast('❌ Lỗi lưu cấu hình Zalo', 'error');
}
var LIC_DATA = [], LIC_FILTER = 'all', LIC_QUERY = '';
var LIC_FILTER_NAMES = {all:'Tất cả', expired:'Hết hạn', warn:'Sắp hết hạn', online:'Đang online'};
function toggleTheme() {
  var light = document.documentElement.getAttribute('data-theme') === 'light';
  if (light) document.documentElement.removeAttribute('data-theme'); else document.documentElement.setAttribute('data-theme', 'light');
  try { localStorage.setItem('tn-theme', light ? 'dark' : 'light'); } catch(e) {}
  syncThemeIcon();
}
function syncThemeIcon() {
  var b = document.getElementById('theme-toggle');
  if (b) b.innerHTML = document.documentElement.getAttribute('data-theme') === 'light' ? '&#127769;' : '&#9728;';
}
function setLicenseFilter(f) {
  LIC_FILTER = (f === LIC_FILTER && f !== 'all') ? 'all' : f;
  applyLicenseFilter();
}
function setLicenseQuery(q) { LIC_QUERY = (q || '').trim().toLowerCase(); applyLicenseFilter(); }
function licenseMatches(l) {
  if (LIC_FILTER === 'expired' && !(l.days_left <= 0)) return false;
  if (LIC_FILTER === 'warn' && !(l.days_left > 0 && l.days_left <= 7)) return false;
  if (LIC_FILTER === 'online' && !((l.online_count || 0) > 0)) return false;
  if (LIC_QUERY) {
    var hay = ((l.name || '') + ' ' + (l.machine_id || '')).toLowerCase();
    if (hay.indexOf(LIC_QUERY) < 0) return false;
  }
  return true;
}
function applyLicenseFilter() {
  var rows = LIC_DATA.filter(licenseMatches);
  renderLicenseTable(rows, LIC_DATA.length > 0);
  document.querySelectorAll('.stat-card[data-filter]').forEach(function(c) {
    c.classList.toggle('active', c.getAttribute('data-filter') === LIC_FILTER);
  });
  var chip = document.getElementById('filter-chip');
  if (chip) {
    var card = document.querySelector('.stat-card[data-filter="' + LIC_FILTER + '"]');
    chip.style.setProperty('--accent', card ? getComputedStyle(card).getPropertyValue('--accent') : '');
    chip.classList.toggle('show', LIC_FILTER !== 'all');
    document.getElementById('filter-chip-text').textContent = 'Đang lọc: ' + LIC_FILTER_NAMES[LIC_FILTER];
  }
  var tc = document.getElementById('total-count');
  if (tc) tc.textContent = (LIC_FILTER !== 'all' || LIC_QUERY) ? (rows.length + ' / ' + LIC_DATA.length + ' license') : (LIC_DATA.length + ' license');
}
document.addEventListener('keydown', function(e) {
  if ((e.key === 'Enter' || e.key === ' ') && e.target && e.target.classList && e.target.classList.contains('clickable')) { e.preventDefault(); e.target.click(); }
});
syncThemeIcon();
async function loadLicenses() {
  const tbody = document.getElementById('license-tbody');
  try {
    const res = await fetch('/licenses');
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const data = await res.json();
    LIC_DATA = data;
    applyLicenseFilter();
    updateStats(data);
    loadOnline();
  } catch(e) {
    console.error(e);
    if (tbody) tbody.innerHTML='<tr><td colspan="10" style="text-align:center;color:var(--red);padding:40px">Lỗi tải license: '+e.message+'</td></tr>';
  }
}
async function loadOnline() {
  try {
    const res = await fetch('/online');
    const data = await res.json();
    document.getElementById('stat-online').textContent = data.count || 0;
    const badgeOnline = document.getElementById('badge-online');
    if (badgeOnline) badgeOnline.textContent = 'Online: ' + (data.count || 0);
  } catch(e) {}
}
function updateStats(data) {
  const total=data.length,
    expired=data.filter(l=>l.days_left<=0).length, warn=data.filter(l=>l.days_left>0&&l.days_left<=7).length;
  document.getElementById('stat-total').textContent=total;
  document.getElementById('stat-expired').textContent=expired;
  document.getElementById('stat-warn').textContent=warn;
  const badgeActive=document.getElementById('badge-active');
  const badgeExpired=document.getElementById('badge-expired');
  const badgeWarn=document.getElementById('badge-warn');
  if (badgeActive) badgeActive.textContent='● '+data.filter(l=>l.days_left>0).length+' Active';
  if (badgeExpired) badgeExpired.textContent='● '+expired+' Expired';
  if (badgeWarn) badgeWarn.textContent='⚠ '+warn+' Expiring';
}
function renderLicenseTable(data, hasAny) {
  const tbody = document.getElementById('license-tbody');
    if (!data.length) { tbody.innerHTML='<tr><td colspan="10" class="empty-row">'+(hasAny?'Không có license nào khớp bộ lọc':'Chưa có license nào')+'</td></tr>'; return; }
  tbody.innerHTML = data.map((l,i) => {
    const days=l.days_left, expireDate=l.expires_at.split('T')[0];
    let st,dh;
    if(days<=0){st='<span class="status status-expired">Hết hạn</span>';dh='<span style="color:var(--red);font-family:Roboto Mono,monospace">Hết hạn</span>';}
    else if(days<=7){st='<span class="status status-warn">Sắp hết</span>';dh='<span style="color:var(--amber);font-family:Roboto Mono,monospace">'+days+' ngày</span>';}
    else{st='<span class="status status-active">Hoạt động</span>';dh='<span style="color:var(--green);font-family:Roboto Mono,monospace">'+days+' ngày</span>';}
    const perms=formatPermissions(l);
    const onlineCount = l.online_count || 0;
    const version = l.version || 'Chưa xác định';
    const online = onlineCount > 0
      ? `<span class="status status-online">Online · ${onlineCount} người</span>`
      : '<span class="status status-offline">Offline</span>';
    const permData=encodeURIComponent(JSON.stringify(l.permissions||{allowed_combos:[]}));
    return `<tr><td style="color:var(--sub);font-family:Roboto Mono,monospace">${i+1}</td><td style="font-weight:600">${l.name}</td><td><span class="mono">${l.machine_id}</span></td><td><span class="mono" style="color:var(--cyan)">${version}</span></td><td style="color:var(--sub);font-family:Roboto Mono,monospace;font-size:12px">${expireDate}</td><td>${dh}</td><td>${perms}</td><td>${online}</td><td>${st}</td><td><div class="actions"><button class="btn btn-green" onclick="openExtend('${l.machine_id}',${days})">Gia Hạn</button><button class="btn btn-amber" onclick="openEditLicense('${l.machine_id}')">Sửa</button><button class="btn btn-cyan" onclick="openPermissions('${l.machine_id}','${l.name}', '${permData}')">Sửa Quyền</button><button class="btn btn-red" onclick="deleteLicense('${l.machine_id}','${l.name}')">Xóa</button></div></td></tr>`;
  }).join('');
}
async function addLicense() {
  const name=document.getElementById('inp-name').value.trim(), mid=document.getElementById('inp-mid').value.trim(), expire=document.getElementById('inp-expire').value;
  if(!name||!mid||!expire){showToast('Điền đầy đủ thông tin!','error');return;}
  const allowed_combos=collectAllowedCombos();
  const allow_change_card=document.getElementById('allow-change-card').checked;
  const res=await fetch('/licenses',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,machine_id:mid,expires_at:expire,permissions:{allow_change_card,allowed_combos}})});
  const data=await res.json();
  if(res.ok){showToast('✓ Đã thêm: '+name,'success');document.getElementById('inp-name').value='';document.getElementById('inp-mid').value='';clearAllowedCombos();loadLicenses();}
  else showToast('❌ '+(data.error||'Lỗi'),'error');
}
async function deleteLicense(mid,name){
  if(!confirm('Xóa license của '+name+'?'))return;
  await fetch('/licenses/'+mid,{method:'DELETE'});
  showToast('✓ Đã xóa: '+name,'success');loadLicenses();
}
async function loadBugLicenses() {
  const tbody = document.getElementById('bug-license-tbody');
  if (!tbody) return;
  try {
    const res = await fetch('/bug-licenses');
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const data = await res.json();
    renderBugLicenseTable(data);
  } catch(e) {
    tbody.innerHTML='<tr><td colspan="6" style="text-align:center;color:var(--red);padding:40px">Lỗi tải license BugDT: '+e.message+'</td></tr>';
  }
}
function renderBugLicenseTable(data) {
  const tbody = document.getElementById('bug-license-tbody');
  const total = document.getElementById('bug-total-count');
  if (total) total.textContent = data.length + ' license';
  if (!data.length) {
    tbody.innerHTML='<tr><td colspan="6" style="text-align:center;color:var(--sub);padding:40px">Chưa có license BugDT nào</td></tr>';
    return;
  }
  tbody.innerHTML = data.map((l,i) => {
    const active = !!l.active;
    const st = active ? '<span class="status status-active">Kích hoạt</span>' : '<span class="status status-expired">Đã tắt</span>';
    const btn = active
      ? `<button class="btn btn-red" onclick="toggleBugLicense('${l.machine_id}',false)">Tắt</button>`
      : `<button class="btn btn-green" onclick="toggleBugLicense('${l.machine_id}',true)">Kích Hoạt</button>`;
    const created = (l.created_at || '').split('T')[0] || '';
    return `<tr><td style="color:var(--sub);font-family:Roboto Mono,monospace">${i+1}</td><td style="font-weight:600">${l.name}</td><td><span class="mono">${l.machine_id}</span></td><td>${st}</td><td style="color:var(--sub);font-family:Roboto Mono,monospace;font-size:12px">${created}</td><td><div class="actions">${btn}<button class="btn btn-red" onclick="deleteBugLicense('${l.machine_id}','${l.name}')">Xóa</button></div></td></tr>`;
  }).join('');
}
async function addBugLicense() {
  const name=document.getElementById('bug-inp-name').value.trim();
  const mid=document.getElementById('bug-inp-mid').value.trim();
  const active=document.getElementById('bug-inp-active').value === 'true';
  if(!name||!mid){showToast('Điền tên và Machine ID BugDT!','error');return;}
  const res=await fetch('/bug-licenses',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,machine_id:mid,active})});
  const data=await res.json();
  if(res.ok){showToast('✓ Đã thêm BugDT: '+name,'success');document.getElementById('bug-inp-name').value='';document.getElementById('bug-inp-mid').value='';loadBugLicenses();}
  else showToast('❌ '+(data.error||'Lỗi'),'error');
}
async function toggleBugLicense(mid, active) {
  const res=await fetch('/bug-licenses/'+mid+'/active',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({active})});
  if(res.ok){showToast(active ? '✓ Đã kích hoạt BugDT' : '✓ Đã tắt BugDT','success');loadBugLicenses();}
  else showToast('❌ Lỗi đổi trạng thái','error');
}
async function deleteBugLicense(mid,name){
  if(!confirm('Xóa license BugDT của '+name+'?'))return;
  await fetch('/bug-licenses/'+mid,{method:'DELETE'});
  showToast('✓ Đã xóa BugDT: '+name,'success');loadBugLicenses();
}
async function loadCallbossAccounts() {
  const tbody = document.getElementById('callboss-account-tbody');
  if (!tbody) return;
  try {
    const res = await fetch('/callboss-accounts');
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const data = await res.json();
    renderCallbossAccountTable(data);
  } catch(e) {
    tbody.innerHTML='<tr><td colspan="8" style="text-align:center;color:var(--red);padding:40px">Lỗi tải account CallBossNet: '+e.message+'</td></tr>';
  }
}
function maskPassword(p) {
  p = String(p || '');
  if (!p) return '';
  if (p.length <= 2) return '•'.repeat(p.length);
  return p[0] + '•'.repeat(Math.min(8, p.length - 2)) + p[p.length - 1];
}
function renderCallbossAccountTable(data) {
  const tbody = document.getElementById('callboss-account-tbody');
  const total = document.getElementById('callboss-total-count');
  if (total) total.textContent = data.length + ' account';
  if (!data.length) {
    tbody.innerHTML='<tr><td colspan="10" style="text-align:center;color:var(--sub);padding:40px">Chưa có account CallBossNet nào</td></tr>';
    return;
  }
  tbody.innerHTML = data.map((a,i) => {
    const active = !!a.active;
    const st = active ? '<span class="status status-active">Kích hoạt</span>' : '<span class="status status-expired">Đã tắt</span>';
    const nomacCount = a.nomac_online_count || 0;
    const onlineParts = [];
    if (a.online) onlineParts.push(`<span class="status status-online" title="${a.online_device_id || ''}">Online</span>`);
    if (nomacCount > 0) onlineParts.push(`<span class="status status-online">NoMac · ${nomacCount} người</span>`);
    const online = onlineParts.length ? onlineParts.join(' ') : '<span class="status status-offline">Offline</span>';
    const btn = active
      ? `<button class="btn btn-red" onclick="toggleCallbossAccount('${a.username}',false)">Tắt</button>`
      : `<button class="btn btn-green" onclick="toggleCallbossAccount('${a.username}',true)">Kích Hoạt</button>`;
    const kick = (a.online || nomacCount > 0) ? `<button class="btn btn-amber" onclick="kickCallbossAccount('${a.username}')">Đá</button>` : '';
    const created = (a.created_at || '').split('T')[0] || '';
    const permission = a.permission || '';
    const expires = (a.expires_at || '').split('T')[0] || '';
    return `<tr><td style="color:var(--sub);font-family:Roboto Mono,monospace">${i+1}</td><td style="font-weight:600">${a.name || ''}</td><td><span class="mono">${a.username}</span></td><td><span class="mono">${maskPassword(a.password)}</span></td><td><span class="status status-online">${permission}</span></td><td style="color:var(--sub);font-family:Roboto Mono,monospace;font-size:12px">${expires}</td><td>${online}</td><td>${st}</td><td style="color:var(--sub);font-family:Roboto Mono,monospace;font-size:12px">${created}</td><td><div class="actions">${btn}${kick}<button class="btn btn-red" onclick="deleteCallbossAccount('${a.username}','${a.name || a.username}')">Xóa</button></div></td></tr>`;
  }).join('');
}
async function addCallbossAccount() {
  const name=document.getElementById('callboss-inp-name').value.trim();
  const username=document.getElementById('callboss-inp-user').value.trim();
  const password=document.getElementById('callboss-inp-pass').value.trim();
  const permission=document.getElementById('callboss-inp-permission').value;
  const expires_at=document.getElementById('callboss-inp-expires').value;
  const active=document.getElementById('callboss-inp-active').value === 'true';
  if(!username||!password){showToast('Điền tài khoản và mật khẩu CallBossNet!','error');return;}
  const res=await fetch('/callboss-accounts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,username,password,permission,expires_at,active})});
  const data=await res.json();
  if(res.ok){showToast('✓ Đã thêm CallBossNet: '+username,'success');document.getElementById('callboss-inp-name').value='';document.getElementById('callboss-inp-user').value='';document.getElementById('callboss-inp-pass').value='';loadCallbossAccounts();}
  else showToast('❌ '+(data.error||'Lỗi'),'error');
}
async function toggleCallbossAccount(username, active) {
  const res=await fetch('/callboss-accounts/'+encodeURIComponent(username)+'/active',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({active})});
  if(res.ok){showToast(active ? '✓ Đã kích hoạt CallBossNet' : '✓ Đã tắt CallBossNet','success');loadCallbossAccounts();}
  else showToast('❌ Lỗi đổi trạng thái','error');
}
async function deleteCallbossAccount(username,name){
  if(!confirm('Xóa account CallBossNet của '+name+'?'))return;
  await fetch('/callboss-accounts/'+encodeURIComponent(username),{method:'DELETE'});
  showToast('✓ Đã xóa CallBossNet: '+name,'success');loadCallbossAccounts();
}
async function kickCallbossAccount(username){
  const res=await fetch('/callboss-accounts/'+encodeURIComponent(username)+'/kick',{method:'POST'});
  if(res.ok){showToast('✓ Đã đá account CallBossNet','success');loadCallbossAccounts();}
  else showToast('❌ Lỗi đá account','error');
}
async function loadRoomInfo() {
  const tbody = document.getElementById('room-info-tbody');
  if (!tbody) return;
  try {
    const res = await fetch('/room-info');
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const data = await res.json();
    renderRoomInfoTable(data);
  } catch(e) {
    tbody.innerHTML='<tr><td colspan="10" style="text-align:center;color:var(--red);padding:40px">Lỗi tải số phòng: '+e.message+'</td></tr>';
  }
}
function renderRoomInfoTable(data) {
  const tbody = document.getElementById('room-info-tbody');
  const total = document.getElementById('room-info-total-count');
  if (total) total.textContent = data.length + ' máy';
  if (!data.length) {
    tbody.innerHTML='<tr><td colspan="10" style="text-align:center;color:var(--sub);padding:40px">Chưa có máy nào gửi số phòng</td></tr>';
    return;
  }
  tbody.innerHTML = data.map((r,i) => {
    const updated = (r.updated_at || '').replace('T',' ').slice(0,19);
    return `<tr>
      <td style="color:var(--sub);font-family:Roboto Mono,monospace">${i+1}</td>
      <td style="font-weight:600">${r.name || ''}</td>
      <td><span class="mono">${r.machine_id || ''}</span></td>
      <td><span class="mono">${r.mode || ''}</span></td>
      <td><span class="mono">${r.tudo || ''}</span></td>
      <td><span class="mono">${r.kenh || ''}</span></td>
      <td><span class="mono" style="color:var(--orange);font-weight:700">${r.phong || ''}</span></td>
      <td><span class="mono">${r.password || ''}</span></td>
      <td><span class="mono">${r.status || ''}</span></td>
      <td style="color:var(--sub);font-family:Roboto Mono,monospace;font-size:12px">${updated}</td>
    </tr>`;
  }).join('');
}
function openExtend(mid,daysLeft){currentExtendId=mid;document.getElementById('extend-info').textContent='Machine ID: '+mid+' · Còn '+daysLeft+' ngày';document.getElementById('modal-extend').classList.add('active');}
function closeModal(){document.getElementById('modal-extend').classList.remove('active');currentExtendId=null;}
async function confirmExtend(){
  const days=parseInt(document.getElementById('extend-days').value);
  if(!days||days<1){showToast('Nhập số ngày hợp lệ','error');return;}
  const res=await fetch('/licenses/'+currentExtendId+'/extend',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({days})});
  if(res.ok){showToast('✓ Đã gia hạn '+days+' ngày','success');closeModal();loadLicenses();}
}
var currentEditLicenseId = null;
function openEditLicense(mid){
  var l = LIC_DATA.find(function(x){return x.machine_id === mid;});
  if(!l){showToast('Không tìm thấy license','error');return;}
  currentEditLicenseId = mid;
  document.getElementById('edit-lic-name').value = l.name || '';
  document.getElementById('edit-lic-mid').value = l.machine_id || '';
  document.getElementById('edit-lic-expire').value = String(l.expires_at || '').split('T')[0];
  document.getElementById('modal-edit-license').classList.add('active');
}
function closeEditLicense(){document.getElementById('modal-edit-license').classList.remove('active');currentEditLicenseId=null;}
async function saveEditLicense(){
  var name = document.getElementById('edit-lic-name').value.trim();
  var mid = document.getElementById('edit-lic-mid').value.trim();
  var expire = document.getElementById('edit-lic-expire').value;
  if(!name || !mid){showToast('Nhập đủ tên và Machine ID','error');return;}
  if(mid !== currentEditLicenseId && !confirm('Đổi Machine ID? Máy khách đang dùng ID cũ sẽ không còn bản quyền.')) return;
  var res = await fetch('/licenses/'+encodeURIComponent(currentEditLicenseId)+'/update',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:name,machine_id:mid,expires_at:expire})});
  var out = {};
  try{out = await res.json();}catch(e){}
  if(res.ok){showToast('✓ Đã lưu thông tin','success');closeEditLicense();loadLicenses();}
  else{showToast('❌ '+(out.error||'Lưu thất bại'),'error');}
}
async function loadFiles() {
  const res=await fetch('/files'), data=await res.json(), tbody=document.getElementById('files-tbody');
  if(!data.length){tbody.innerHTML='<tr><td colspan="6" style="text-align:center;color:var(--sub);padding:40px">Chưa có file nào</td></tr>';return;}
  const base=window.location.origin;
  tbody.innerHTML=data.map((f,i)=>`<tr><td style="color:var(--sub);font-family:Roboto Mono,monospace">${i+1}</td><td style="font-weight:600">📦 ${f.name}</td><td style="font-family:Roboto Mono,monospace;color:var(--sub)">${f.size} KB</td><td style="font-family:Roboto Mono,monospace;color:var(--sub);font-size:12px">${f.uploaded_at}</td><td><span class="mono" style="font-size:11px;cursor:pointer" onclick="copyUrl('${base}/files/${f.name}/download')" title="Click để copy">/files/${f.name}/download ✎</span></td><td><div class="actions"><a href="/files/${f.name}/download" class="btn btn-cyan" style="text-decoration:none">⬇ Tải</a><button class="btn btn-red" onclick="deleteFile('${f.name}')">Xóa</button></div></td></tr>`).join('');
}
async function uploadFile(file) {
  if(!file)return;
  if(!file.name.endsWith('.zip')){showToast('Chỉ chấp nhận file .zip','error');return;}
  const progress=document.getElementById('upload-progress'),fill=document.getElementById('progress-fill'),status=document.getElementById('upload-status'),urlBox=document.getElementById('file-url-box');
  progress.style.display='block';urlBox.style.display='none';fill.style.width='0%';status.textContent='Đang upload '+file.name+'...';
  const formData=new FormData();formData.append('file',file);
  const xhr=new XMLHttpRequest();
  xhr.upload.onprogress=e=>{if(e.lengthComputable){const pct=Math.round(e.loaded/e.total*100);fill.style.width=pct+'%';status.textContent='Đang upload... '+pct+'%';}};
  xhr.onload=()=>{if(xhr.status===200){const res=JSON.parse(xhr.responseText);status.textContent='✓ Upload thành công!';fill.style.width='100%';const fullUrl=window.location.origin+res.url;urlBox.style.display='block';urlBox.textContent='📋 Click để copy: '+fullUrl;urlBox._url=fullUrl;showToast('✓ Upload thành công: '+file.name,'success');loadFiles();}else{status.textContent='❌ Upload thất bại';showToast('❌ Upload thất bại','error');}};
  xhr.open('POST','/files/upload');xhr.send(formData);
}
async function deleteFile(name){if(!confirm('Xóa file '+name+'?'))return;const res=await fetch('/files/'+name,{method:'DELETE'});if(res.ok){showToast('✓ Đã xóa: '+name,'success');loadFiles();}}
function copyUrl(url){navigator.clipboard.writeText(url).then(()=>showToast('✓ Đã copy URL','success'));}
function copyUrlBox(){const box=document.getElementById('file-url-box');if(box._url)navigator.clipboard.writeText(box._url).then(()=>showToast('✓ Đã copy URL','success'));}
const dz=document.getElementById('drop-zone');
if (dz) {
  dz.addEventListener('dragover',e=>{e.preventDefault();dz.classList.add('drag-over');});
  dz.addEventListener('dragleave',()=>dz.classList.remove('drag-over'));
  dz.addEventListener('drop',e=>{e.preventDefault();dz.classList.remove('drag-over');const file=e.dataTransfer.files[0];if(file)uploadFile(file);});
}
function showToast(msg,type='success'){const t=document.getElementById('toast');t.textContent=msg;t.className='toast '+type+' show';setTimeout(()=>t.className='toast',3000);}
const modalExtend=document.getElementById('modal-extend');
if (modalExtend) modalExtend.addEventListener('click',function(e){if(e.target===this)closeModal();});
const modalEditLic=document.getElementById('modal-edit-license');
if (modalEditLic) modalEditLic.addEventListener('click',function(e){if(e.target===this)closeEditLicense();});
const modalPermissions=document.getElementById('modal-permissions');
if (modalPermissions) modalPermissions.addEventListener('click',function(e){if(e.target===this)closePermissionsModal();});
if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initPage);
else initPage();
</script>
</body>
</html>
"""

@app.route('/config', methods=['GET'])
def get_config():
    return jsonify(load_config())

@app.route('/config', methods=['POST'])
def set_config():
    data = request.json
    cfg = load_config()
    if 'room_name' in data:
        cfg['room_name'] = data.get('room_name', '')
    if 'zalo_share_room' in data:
        cfg['zalo_share_room'] = bool(data.get('zalo_share_room'))
    save_config(cfg)
    return jsonify({'success': True, **cfg})

@app.route('/version', methods=['GET'])
def get_version():
    server = load_version_config()
    client_version = (request.args.get('client_version') or '').strip()
    client_parsed = parse_version(client_version) if client_version else None
    server_parsed = parse_version(server['version'])
    return jsonify({
        'version': server['version'],
        'updated_at': server['updated_at'],
        'release_notes': server.get('release_notes', ''),
        'updater_version': server.get('updater_version', ''),
        'client_version': client_version,
        'update_available': bool(client_parsed and server_parsed and client_parsed < server_parsed)
    })

@app.route('/version', methods=['POST'])
def set_version():
    data = request.json or {}
    version = str(data.get('version') or '').strip()
    release_notes = str(data.get('release_notes') or '').strip()
    updater_version = str(data.get('updater_version') or '').strip()
    if not version or parse_version(version) is None:
        return jsonify({'error': 'version không hợp lệ, ví dụ 1.1 hoặc 2.0.3'}), 400
    if updater_version and parse_version(updater_version) is None:
        return jsonify({'error': 'Phiên bản updater không hợp lệ, ví dụ 1.1 hoặc 2.0'}), 400
    saved = save_version_config(version, release_notes, updater_version)
    return jsonify({'success': True, **saved})

@app.route('/')
def home():
    return render_template_string(HTML, initial_licenses=build_license_rows())

# Tu dong chuyen ID cu -> ID moi (khong gioi han thoi gian, moi license chuyen duoc 1 lan)
def try_migrate_machine_id(licenses, new_id, old_id, device_name=''):
    new_id = str(new_id or '').strip()
    old_id = str(old_id or '').strip()
    if not new_id or not old_id or new_id == old_id:
        return None
    lic = next((l for l in licenses if l.get('machine_id') == old_id), None)
    if not lic:
        return None
    if any(l.get('machine_id') == new_id for l in licenses):
        return None
    lic.setdefault('id_history', []).append({
        'old': old_id, 'new': new_id,
        'at': now_vn().isoformat(), 'device_name': str(device_name or '')[:60],
    })
    lic['machine_id'] = new_id
    save_licenses(licenses)
    app.logger.info("Migrated machine_id %s -> %s (%s)", old_id, new_id, lic.get('name', ''))
    return lic

@app.route('/check-key', methods=['GET'])
def check_key():
    machine_id = request.args.get('machine_id') or request.args.get('id')
    device_id = request.args.get('device_id')
    device_name = request.args.get('device_name', '')
    if not machine_id:
        return jsonify({'error': 'missing_machine_id'}), 400
    licenses = load_licenses()
    lic = next((l for l in licenses if l['machine_id'] == machine_id), None)
    if not lic:
        lic = try_migrate_machine_id(licenses, machine_id, request.args.get('old_id'), device_name)
    if not lic:
        return jsonify({'error': 'not_found'}), 404
    now    = now_vn()
    expire = datetime.fromisoformat(lic['expires_at'])
    if expire.tzinfo is None:
        expire = expire.replace(tzinfo=TZ_VN)
    diff = expire - now
    if diff.total_seconds() < 0:
        # Vẫn trả tên để client điền sẵn khi gia hạn license đã hết hạn.
        return jsonify({'error': 'expired', 'name': lic.get('name', '')}), 403
    expire_in_days = diff.total_seconds() / 86400
    cfg = load_config()
    online = load_online()
    online_id = get_online_key(machine_id, device_id)
    online[online_id] = {
        'machine_id': machine_id,
        'device_id': device_id or online_id,
        'device_name': device_name,
        'name': lic.get('name', ''),
        'last_seen': now.isoformat()
    }
    save_online(online)
    return jsonify({
        'name':           lic['name'],
        'room_name':      cfg.get('room_name', ''),
        'expire_in_days': expire_in_days,
        'expires_at':     lic['expires_at'],
        'permissions':    normalize_permissions(lic.get('permissions', {}))
    }), 200

@app.route('/heartbeat', methods=['POST'])
def heartbeat():
    data = request.json or {}
    machine_id = data.get('machine_id') or data.get('id')
    device_id = data.get('device_id')
    device_name = data.get('device_name', '')
    if not machine_id:
        return jsonify({'error': 'missing_machine_id'}), 400
    licenses = load_licenses()
    lic = next((l for l in licenses if l['machine_id'] == machine_id), None)
    if not lic:
        return jsonify({'error': 'not_found'}), 404
    online = load_online()
    online_id = get_online_key(machine_id, device_id)
    online[online_id] = {
        'machine_id': machine_id,
        'device_id': device_id or online_id,
        'device_name': device_name,
        'name': lic.get('name', data.get('name', '')),
        'version': str(data.get('version') or '').strip(),
        'last_seen': now_vn().isoformat()
    }
    save_online(online)
    return jsonify({'success': True, **get_online_info()}), 200

@app.route('/check-bug-key', methods=['GET'])
def check_bug_key():
    machine_id = request.args.get('machine_id') or request.args.get('id')
    device_id = request.args.get('device_id')
    device_name = request.args.get('device_name', '')
    if not machine_id:
        return jsonify({'error': 'missing_machine_id'}), 400
    licenses = load_bug_licenses()
    lic = next((l for l in licenses if l.get('machine_id') == machine_id), None)
    if not lic:
        return jsonify({'error': 'not_found'}), 404
    if not bool(lic.get('active', True)):
        return jsonify({'error': 'inactive'}), 403
    online = load_online()
    online_id = 'BUG-' + get_online_key(machine_id, device_id)
    online[online_id] = {
        'machine_id': machine_id,
        'device_id': device_id or online_id,
        'device_name': device_name,
        'name': lic.get('name', ''),
        'tool': 'BugDT',
        'last_seen': now_vn().isoformat()
    }
    save_online(online)
    return jsonify({
        'valid': True,
        'name': lic.get('name', ''),
        'machine_id': machine_id,
        'active': True
    }), 200

@app.route('/heartbeat-bug', methods=['POST'])
def heartbeat_bug():
    data = request.json or {}
    machine_id = data.get('machine_id') or data.get('id')
    device_id = data.get('device_id')
    device_name = data.get('device_name', '')
    if not machine_id:
        return jsonify({'error': 'missing_machine_id'}), 400
    licenses = load_bug_licenses()
    lic = next((l for l in licenses if l.get('machine_id') == machine_id), None)
    if not lic:
        return jsonify({'error': 'not_found'}), 404
    if not bool(lic.get('active', True)):
        return jsonify({'error': 'inactive'}), 403
    online = load_online()
    online_id = 'BUG-' + get_online_key(machine_id, device_id)
    online[online_id] = {
        'machine_id': machine_id,
        'device_id': device_id or online_id,
        'device_name': device_name,
        'name': lic.get('name', data.get('name', '')),
        'tool': 'BugDT',
        'last_seen': now_vn().isoformat()
    }
    save_online(online)
    return jsonify({'success': True, **get_online_info()}), 200

@app.route('/online', methods=['GET'])
def online_users():
    return jsonify(get_online_info())

def build_bug_license_rows():
    licenses = [normalize_bug_license(item, i) for i, item in enumerate(load_bug_licenses())]
    return licenses

def build_callboss_account_rows():
    accounts = [normalize_callboss_account(item, i) for i, item in enumerate(load_callboss_accounts())]
    online = get_callboss_online()
    nomac_online = get_callboss_nomac_online()
    nomac_by_username = {}
    for info in nomac_online.values():
        username = info.get('username', '')
        if username:
            nomac_by_username.setdefault(username, []).append(info)
    for acc in accounts:
        info = online.get(acc.get('username'))
        nomac_users = nomac_by_username.get(acc.get('username'), [])
        acc['online'] = bool(info)
        acc['online_device_id'] = info.get('device_id', '') if info else ''
        acc['online_device_name'] = info.get('device_name', '') if info else ''
        acc['last_seen'] = info.get('last_seen', '') if info else ''
        acc['nomac_online_count'] = len(nomac_users)
        acc['nomac_online_users'] = nomac_users
    return accounts

def build_license_rows():
    licenses = load_licenses()
    now = today()
    online_info = get_online_info()
    online_by_machine = {}
    for user in online_info.get('users', []):
        mid = user.get('machine_id', '')
        online_by_machine.setdefault(mid, []).append(user)
    result = []
    for l in licenses:
        expire    = parse_date(l['expires_at'])
        days_left = (expire - now).days
        users = online_by_machine.get(l['machine_id'], [])
        version = next(
            (str(user.get('version') or '').strip() for user in users if str(user.get('version') or '').strip()),
            '',
        )
        result.append({
            **l,
            'days_left': days_left,
            'status': 'active' if days_left > 0 else 'expired',
            'online_count': len(users),
            'online_users': users,
            'version': version
        })
    return result

def find_license_name(machine_id):
    machine_id = str(machine_id or '').strip()
    for lic in load_licenses():
        if str(lic.get('machine_id', '')).strip() == machine_id:
            return str(lic.get('name', '')).strip()
    return ''

def build_room_info_rows():
    data = load_room_info()
    rows = []
    now = now_vn()
    for machine_id, info in data.items():
        if not isinstance(info, dict):
            continue
        updated_at = info.get('updated_at', '')
        stale = False
        try:
            last_seen = datetime.fromisoformat(str(updated_at))
            if last_seen.tzinfo is None:
                last_seen = last_seen.replace(tzinfo=TZ_VN)
            stale = (now - last_seen).total_seconds() > ROOM_INFO_TIMEOUT_SECONDS
        except (TypeError, ValueError):
            stale = True
        rows.append({
            'machine_id': machine_id,
            'name': str(info.get('name') or find_license_name(machine_id) or '').strip(),
            'mode': str(info.get('mode', '')).strip(),
            'option': str(info.get('option') or info.get('map') or '').strip(),
            'tudo': str(info.get('tudo', '')).strip(),
            'kenh': str(info.get('kenh', '')).strip(),
            'phong': str(info.get('phong', '')).strip(),
            'password': str(info.get('password', '')).strip(),
            'status': 'Mất kết nối' if stale else str(info.get('status', '')).strip(),
            'device_id': str(info.get('device_id', '')).strip(),
            'device_name': str(info.get('device_name', '')).strip(),
            'updated_at': updated_at,
            'stale': stale,
        })
    rows.sort(key=lambda item: item.get('updated_at', ''), reverse=True)
    return rows

@app.route('/payment/create', methods=['POST'])
def create_payment_order():
    data = request.get_json(silent=True) or {}
    machine_id = str(data.get('machine_id') or '').strip()
    requested_name = str(data.get('name') or '').strip()
    try:
        days = int(data.get('days', 0))
    except (TypeError, ValueError):
        days = 0
    if not machine_id or days not in SEPAY_PACKAGES:
        return jsonify({'error': 'machine_id hoặc gói gia hạn không hợp lệ'}), 400
    payment_cfg = load_payment_config()
    gateway = payment_cfg['active_gateway']
    if gateway == 'sepay':
        sepay_usage = payment_usage().get('sepay', {})
        sepay_limit = int(payment_cfg['limits'].get('sepay', 0) or 0)
        if sepay_limit and int(sepay_usage.get('month', 0) or 0) >= sepay_limit:
            return jsonify({'error': 'SePay đã hết lượt trong tháng', 'code': 'SEPAY_LIMIT_REACHED'}), 429
    if not SEPAY_BANK_CODE or not SEPAY_ACCOUNT_NO:
        return jsonify({'error': 'Server chưa cấu hình tài khoản SePay'}), 503
    licenses = load_licenses()
    license_item = next((x for x in licenses if str(x.get('machine_id', '')).strip() == machine_id), None)
    if not license_item and not requested_name:
        return jsonify({'error': 'Người dùng mới cần nhập tên'}), 400
    display_name = str((license_item or {}).get('name') or requested_name).strip()
    amount = SEPAY_PACKAGES[days]
    order_id = 'TN-' + now_vn().strftime('%Y%m%d%H%M%S') + '-' + secrets.token_hex(3).upper()
    expires_at = (now_vn() + timedelta(minutes=10)).isoformat()
    machine_token = re.sub(r'[^A-Za-z0-9]', '', machine_id).upper()
    machine_suffix = machine_token[-3:]
    invoice_code = secrets.token_hex(4).upper()
    content = f'TN-{invoice_code}-{machine_suffix}-{days}'
    order = {
        'order_id': order_id, 'machine_id': machine_id, 'days': days,
        'name': display_name,
        'gateway': gateway,
        'amount': amount, 'transfer_content': content,
        'invoice_code': invoice_code,
        'status': 'pending', 'created_at': now_vn().isoformat(),
        'expires_at': expires_at,
        'transaction_id': None,
    }
    orders = load_payment_orders()
    orders.append(order)
    save_payment_orders(orders)
    qr_url = build_payment_qr(amount, content)
    result = {
        **order,
        'qr_url': qr_url,
        # Thông tin nhận tiền (vốn đã nằm trong QR) để client hiển thị cho người dùng chuyển khoản thủ công.
        'bank_code': SEPAY_BANK_CODE,
        'account_no': SEPAY_ACCOUNT_NO,
        'account_name': SEPAY_ACCOUNT_NAME,
        # Số giây còn lại tính theo đồng hồ server: client không phải tin vào đồng hồ máy người dùng.
        'expires_in': max(0, int((parse_datetime(expires_at) - now_vn()).total_seconds())),
    }
    # Trả sẵn ảnh QR để client khỏi phải gọi thêm một request tới SePay.
    try:
        qr_resp = requests.get(qr_url, timeout=6)
        if qr_resp.ok and qr_resp.content:
            result['qr_base64'] = base64.b64encode(qr_resp.content).decode('ascii')
    except Exception:
        pass  # client sẽ tự tải qua qr_url
    return jsonify(result)

@app.route('/ping', methods=['GET'])
def ping():
    # Endpoint nhẹ để client "đánh thức" server Render trước khi tạo đơn.
    return 'ok'

@app.route('/payment/<order_id>', methods=['GET'])
def payment_status(order_id):
    orders = load_payment_orders()
    order = next((x for x in orders if x.get('order_id') == order_id), None)
    if not order:
        return jsonify({'error': 'Không tìm thấy đơn'}), 404
    if order.get('status') == 'pending':
        try:
            if parse_datetime(str(order.get('expires_at', ''))) <= now_vn():
                orders = [x for x in orders if x.get('order_id') != order_id]
                save_payment_orders(orders)
                return jsonify({'error': 'Đơn thanh toán đã hết hạn', 'status': 'expired'}), 410
        except Exception:
            pass
    return jsonify(order)

@app.route('/payment-config', methods=['GET', 'POST'])
def payment_config():
    cfg = load_payment_config()
    if request.method == 'POST':
        data = request.get_json(silent=True) or {}
        gateway = str(data.get('active_gateway') or '').strip().lower()
        if gateway not in PAYMENT_GATEWAYS:
            return jsonify({'error': 'Cổng thanh toán không hợp lệ'}), 400
        limits = data.get('limits') if isinstance(data.get('limits'), dict) else {}
        normalized_limits = {}
        for name in PAYMENT_GATEWAYS:
            try:
                normalized_limits[name] = max(0, int(limits.get(name, cfg['limits'][name])))
            except (TypeError, ValueError):
                return jsonify({'error': 'Hạn mức không hợp lệ'}), 400
        try:
            adjustment = max(0, int(data.get('adjustment', cfg['adjustments'].get(now_vn().strftime('%Y-%m'), 0)) or 0))
        except (TypeError, ValueError):
            return jsonify({'error': 'Số lượt bù không hợp lệ'}), 400
        app_cfg = load_config()
        app_cfg['payment_gateway'] = gateway
        app_cfg['payment_limits'] = normalized_limits
        month_key = now_vn().strftime('%Y-%m')
        adjustments = app_cfg.get('payment_usage_adjustment') if isinstance(app_cfg.get('payment_usage_adjustment'), dict) else {}
        totals = app_cfg.get('payment_usage_totals') if isinstance(app_cfg.get('payment_usage_totals'), dict) else {}
        old_adjustment = int(adjustments.get(month_key, 0) or 0)
        if month_key in totals:
            totals[month_key] = max(0, int(totals.get(month_key, 0) or 0) + adjustment - old_adjustment)
        adjustments[month_key] = adjustment
        app_cfg['payment_usage_adjustment'] = adjustments
        app_cfg['payment_usage_totals'] = totals
        save_config(app_cfg)
        cfg = {'active_gateway': gateway, 'limits': normalized_limits, 'adjustments': adjustments, 'totals': totals}
    usage = payment_usage()
    for name in PAYMENT_GATEWAYS:
        limit = cfg['limits'][name]
        used = usage[name]['month']
        usage[name]['limit'] = limit
        usage[name]['remaining'] = max(0, limit - used) if limit else None
    if request.method == 'POST':
        sepay = usage.get('sepay', {})
        sepay_limit = int(sepay.get('limit', 0) or 0)
        month_key = now_vn().strftime('%Y-%m')
        app_cfg = load_config()
        alerted = app_cfg.get('payment_usage_alerted') if isinstance(app_cfg.get('payment_usage_alerted'), dict) else {}
        if sepay_limit and int(sepay.get('remaining', 0) or 0) == 0 and not alerted.get(month_key):
            if notify_telegram_sepay_exhausted(month_key, int(sepay.get('month', 0) or 0), sepay_limit):
                alerted[month_key] = True
        elif not sepay_limit or int(sepay.get('remaining', 0) or 0) > 0:
            alerted.pop(month_key, None)
        app_cfg['payment_usage_alerted'] = alerted
        save_config(app_cfg)
    return jsonify({**cfg, 'usage': usage, 'month': now_vn().strftime('%Y-%m')})

@app.route('/payment/sepay-webhook', methods=['POST'])
def sepay_webhook():
    if not payment_webhook_authorized():
        return jsonify({'error': 'unauthorized'}), 401
    payload = request.get_json(silent=True) or request.form.to_dict()
    if str(payload.get('transferType', 'IN')).upper() not in ('IN', 'CREDIT'):
        return jsonify({'ignored': True}), 201
    try:
        amount = int(float(payload.get('transferAmount') or payload.get('amount') or 0))
    except (TypeError, ValueError):
        amount = 0
    content = str(payload.get('content') or payload.get('description') or '').upper()
    transaction_id = str(payload.get('id') or payload.get('transactionId') or '').strip()
    if not transaction_id or amount <= 0:
        return jsonify({'error': 'payload giao dịch không hợp lệ'}), 400
    _t = {'start': time.monotonic()}
    def _lap(name):
        now = time.monotonic()
        _t[name] = round(now - _t.get('_last', _t['start']), 2)
        _t['_last'] = now
    orders = load_payment_orders()
    _lap('load_orders')
    normalized_content = re.sub(r'[^A-Z0-9]', '', content)
    order = next(
        (
            x for x in orders
            if x.get('status') == 'pending'
            and parse_datetime(str(x.get('expires_at', '9999-12-31T23:59:59+07:00'))) > now_vn()
            and re.sub(r'[^A-Z0-9]', '', str(x.get('transfer_content', '')).upper()) in normalized_content
            and int(x.get('amount', 0)) == amount
        ),
        None,
    )
    if not order:
        return jsonify({'matched': False, 'reason': 'Không tìm thấy đơn phù hợp với nội dung và số tiền'}), 201
    if any(x.get('transaction_id') == transaction_id for x in orders):
        return jsonify({'matched': True, 'duplicate': True}), 201
    licenses = load_licenses()
    _lap('load_licenses')
    license_item = next(
        (x for x in licenses if x.get('machine_id') == order.get('machine_id')),
        None,
    )
    if not license_item:
        license_item = {
            'id': len(licenses) + 1,
            'name': str(order.get('name') or '').strip(),
            'machine_id': order['machine_id'],
            'created_at': now_vn().isoformat(),
            'permissions': normalize_permissions({'allowed_combos': [{'mode': 'Tất cả', 'option': 'Tất cả'}]}),
        }
        licenses.append(license_item)
    elif not str(license_item.get('name') or '').strip() and order.get('name'):
        license_item['name'] = str(order['name']).strip()
    license_item['expires_at'] = compute_extended_expiry(license_item.get('expires_at'), order['days'])
    save_licenses(licenses)
    _lap('save_licenses')
    order['status'] = 'paid'
    order['transaction_id'] = transaction_id
    order['paid_at'] = now_vn().isoformat()
    save_payment_orders(orders)
    _lap('save_orders')
    # License và đơn đã ghi xong (bắt buộc, làm trước). Gửi Telegram ngay, trước các bước phụ như thống kê.
    try:
        notify_telegram_payment(order, transaction_id)
    except Exception as exc:
        app.logger.error("notify_telegram_payment failed: %s", exc)
    _lap('telegram')
    try:
        record_payment_usage()
    except Exception as exc:
        app.logger.error("record_payment_usage failed: %s", exc)
    _lap('record_usage')
    app.logger.warning(
        "[sepay-webhook] order=%s tx=%s timing(s): %s total=%.2f",
        order.get('order_id'), transaction_id,
        ' '.join(f"{k}={v}" for k, v in _t.items() if k not in ('start', '_last')),
        time.monotonic() - _t['start'],
    )
    return jsonify({'matched': True, 'status': 'paid', 'machine_id': order['machine_id'], 'new_expire': license_item['expires_at']}), 201
@app.route('/payment-orders', methods=['GET'])
def list_payment_orders():
    orders = load_payment_orders()
    cutoff = now_vn() - timedelta(hours=24)
    kept = []
    for order in orders:
        if order.get('status') == 'pending':
            try:
                expires = parse_datetime(str(order.get('expires_at', '')))
                if expires <= now_vn():
                    continue
            except Exception:
                try:
                    created = parse_date(str(order.get('created_at', '')))
                    if created < cutoff:
                        continue
                except Exception:
                    pass
        kept.append(order)
    if len(kept) != len(orders):
        save_payment_orders(kept)
    return jsonify(kept)

@app.route('/payment-orders/<order_id>', methods=['DELETE'])
def delete_payment_order(order_id):
    orders = load_payment_orders()
    kept = [x for x in orders if x.get('order_id') != order_id]
    if len(kept) == len(orders):
        return jsonify({'error': 'not_found'}), 404
    save_payment_orders(kept)
    return jsonify({'success': True})

@app.route('/licenses', methods=['GET'])
def list_licenses():
    return jsonify(build_license_rows())

@app.route('/licenses', methods=['POST'])
def add_license():
    data = request.json
    licenses = load_licenses()
    if any(l['machine_id'] == data['machine_id'] for l in licenses):
        return jsonify({'error': 'machine_id đã tồn tại'}), 400
    new_lic = {
        'id':         len(licenses) + 1,
        'name':       data['name'],
        'machine_id': data['machine_id'],
        'expires_at': data['expires_at'] + 'T23:59:59',
        'created_at': now_vn().isoformat(),
        'permissions': normalize_permissions(data.get('permissions', {}))
    }
    licenses.append(new_lic)
    save_licenses(licenses)
    return jsonify(new_lic), 201

@app.route('/licenses/<machine_id>', methods=['DELETE'])
def delete_license(machine_id):
    licenses = load_licenses()
    licenses = [l for l in licenses if l['machine_id'] != machine_id]
    save_licenses(licenses)
    return jsonify({'success': True})

@app.route('/licenses/<machine_id>/permissions', methods=['POST'])
def update_license_permissions(machine_id):
    data = request.json or {}
    licenses = load_licenses()
    for l in licenses:
        if l['machine_id'] == machine_id:
            l['permissions'] = normalize_permissions(data.get('permissions', {}))
            save_licenses(licenses)
            return jsonify({'success': True, 'permissions': l['permissions']})
    return jsonify({'error': 'not_found'}), 404

@app.route('/licenses/<machine_id>/extend', methods=['POST'])
def extend_license(machine_id):
    data = request.json
    days = int(data.get('days', 30))
    licenses = load_licenses()
    for l in licenses:
        if l['machine_id'] == machine_id:
            l['expires_at'] = compute_extended_expiry(l.get('expires_at'), days)
            save_licenses(licenses)
            return jsonify({'success': True, 'new_expire': l['expires_at']})
    return jsonify({'error': 'not_found'}), 404

@app.route('/licenses/<machine_id>/update', methods=['POST'])
def update_license_info_route(machine_id):
    data = request.json or {}
    licenses = load_licenses()
    lic = next((l for l in licenses if l['machine_id'] == machine_id), None)
    if not lic:
        return jsonify({'error': 'not_found'}), 404
    name = str(data.get('name', lic.get('name', ''))).strip()
    new_id = str(data.get('machine_id', machine_id)).strip()
    expire_day = str(data.get('expires_at', '')).strip()[:10]
    if not name or not new_id:
        return jsonify({'error': 'Tên và Machine ID không được để trống'}), 400
    if new_id != machine_id and any(l['machine_id'] == new_id for l in licenses):
        return jsonify({'error': 'Machine ID mới đã tồn tại'}), 400
    if expire_day:
        try:
            datetime.fromisoformat(expire_day)
        except Exception:
            return jsonify({'error': 'Ngày hết hạn không hợp lệ'}), 400
        lic['expires_at'] = expire_day + 'T23:59:59'
    lic['name'] = name
    if new_id != machine_id:
        lic.setdefault('id_history', []).append({
            'old': machine_id, 'new': new_id,
            'at': now_vn().isoformat(), 'device_name': 'admin',
        })
        lic['machine_id'] = new_id
    save_licenses(licenses)
    return jsonify({'success': True, 'license': lic})

@app.route('/bug-licenses', methods=['GET'])
def list_bug_licenses():
    return jsonify(build_bug_license_rows())

@app.route('/bug-licenses', methods=['POST'])
def add_bug_license():
    data = request.json or {}
    machine_id = str(data.get('machine_id', '')).strip()
    name = str(data.get('name', '')).strip()
    if not name or not machine_id:
        return jsonify({'error': 'Thiếu tên hoặc machine_id'}), 400
    licenses = build_bug_license_rows()
    if any(l.get('machine_id') == machine_id for l in licenses):
        return jsonify({'error': 'machine_id BugDT đã tồn tại'}), 400
    new_lic = {
        'id': len(licenses) + 1,
        'name': name,
        'machine_id': machine_id,
        'active': bool(data.get('active', True)),
        'created_at': now_vn().isoformat()
    }
    licenses.append(new_lic)
    save_bug_licenses(licenses)
    return jsonify(new_lic), 201

@app.route('/bug-licenses/<machine_id>/active', methods=['POST'])
def set_bug_license_active(machine_id):
    data = request.json or {}
    licenses = build_bug_license_rows()
    for l in licenses:
        if l.get('machine_id') == machine_id:
            l['active'] = bool(data.get('active', True))
            save_bug_licenses(licenses)
            return jsonify({'success': True, 'active': l['active']})
    return jsonify({'error': 'not_found'}), 404

@app.route('/bug-licenses/<machine_id>', methods=['DELETE'])
def delete_bug_license(machine_id):
    licenses = [l for l in build_bug_license_rows() if l.get('machine_id') != machine_id]
    for i, l in enumerate(licenses, start=1):
        l['id'] = i
    save_bug_licenses(licenses)
    return jsonify({'success': True})

@app.route('/callboss-login', methods=['POST'])
def callboss_login():
    data = request.json or {}
    username = str(data.get('username', '')).strip()
    password = str(data.get('password', '')).strip()
    device_id = str(data.get('device_id', '')).strip()
    device_name = str(data.get('device_name', '')).strip()
    session_id = str(data.get('session_id', '')).strip()
    if not username or not password:
        return jsonify({'valid': False, 'error': 'missing_username_or_password'}), 400
    if not device_id or not session_id:
        return jsonify({'valid': False, 'error': 'missing_device_or_session'}), 400
    accounts = build_callboss_account_rows()
    acc = next((a for a in accounts if a.get('username') == username), None)
    if not acc:
        return jsonify({'valid': False, 'error': 'not_found'}), 404
    if not bool(acc.get('active', True)):
        return jsonify({'valid': False, 'error': 'inactive'}), 403
    if acc.get('password') != password:
        return jsonify({'valid': False, 'error': 'wrong_password'}), 403
    online = get_callboss_online()
    current = online.get(username)
    if current and current.get('session_id') != session_id:
        return jsonify({
            'valid': False,
            'error': 'already_online',
            'online_device_id': current.get('device_id', ''),
            'online_device_name': current.get('device_name', ''),
            'online_session_id': current.get('session_id', ''),
            'last_seen': current.get('last_seen', '')
        }), 409
    online[username] = {
        'username': username,
        'device_id': device_id,
        'device_name': device_name,
        'session_id': session_id,
        'name': acc.get('name', ''),
        'last_seen': now_vn().isoformat()
    }
    save_callboss_online(online)
    return jsonify({
        'valid': True,
        'name': acc.get('name', ''),
        'username': acc.get('username', ''),
        'device_id': device_id,
        'active': True
    }), 200

@app.route('/callboss-login-nomac', methods=['POST'])
def callboss_login_nomac():
    data = request.json or {}
    username = str(data.get('username', '')).strip()
    password = str(data.get('password', '')).strip()
    device_id = str(data.get('device_id', '')).strip()
    device_name = str(data.get('device_name', '')).strip()
    session_id = str(data.get('session_id', '')).strip()
    if not username or not password:
        return jsonify({'valid': False, 'error': 'missing_username_or_password'}), 400
    accounts = build_callboss_account_rows()
    acc = next((a for a in accounts if a.get('username') == username), None)
    if not acc:
        return jsonify({'valid': False, 'error': 'not_found'}), 404
    if not bool(acc.get('active', True)):
        return jsonify({'valid': False, 'error': 'inactive'}), 403
    if acc.get('password') != password:
        return jsonify({'valid': False, 'error': 'wrong_password'}), 403
    if session_id:
        online = get_callboss_nomac_online()
        online[session_id] = {
            'username': username,
            'device_id': device_id,
            'device_name': device_name,
            'session_id': session_id,
            'name': acc.get('name', ''),
            'last_seen': now_vn().isoformat()
        }
        save_callboss_nomac_online(online)
    return jsonify({
        'valid': True,
        'name': acc.get('name', ''),
        'username': acc.get('username', ''),
        'device_id': device_id,
        'active': True,
        'no_limit': True
    }), 200

def is_auto_account_valid(acc):
    if not bool(acc.get('active', True)):
        return False, 'inactive'
    if str(acc.get('permission', '')).strip().upper() != 'AUTO':
        return False, 'missing_auto_permission'
    try:
        expires_at = str(acc.get('expires_at') or '2099-12-31T23:59:59').strip()
        if len(expires_at) == 10:
            expires_at += 'T23:59:59'
        expire = datetime.fromisoformat(expires_at)
        if expire.tzinfo is None:
            expire = expire.replace(tzinfo=TZ_VN)
        if expire < now_vn():
            return False, 'expired'
    except Exception:
        return False, 'invalid_expire'
    return True, ''

@app.route('/tndragon-net-login', methods=['POST'])
def tndragon_net_login():
    data = request.json or {}
    username = str(data.get('username', '')).strip()
    password = str(data.get('password', '')).strip()
    device_id = str(data.get('device_id', '')).strip()
    device_name = str(data.get('device_name', '')).strip()
    session_id = str(data.get('session_id', '')).strip()
    if not username or not password:
        return jsonify({'valid': False, 'error': 'missing_username_or_password'}), 400
    if not device_id or not session_id:
        return jsonify({'valid': False, 'error': 'missing_device_or_session'}), 400
    accounts = build_callboss_account_rows()
    acc = next((a for a in accounts if a.get('username') == username), None)
    if not acc:
        return jsonify({'valid': False, 'error': 'not_found'}), 404
    if acc.get('password') != password:
        return jsonify({'valid': False, 'error': 'wrong_password'}), 403
    ok, err = is_auto_account_valid(acc)
    if not ok:
        return jsonify({'valid': False, 'error': err}), 403
    device_id = str(data.get('device_id', '')).strip()
    device_name = str(data.get('device_name', '')).strip()
    session_id = str(data.get('session_id', '')).strip()
    online = get_callboss_online()
    online[username] = {
        'username': username,
        'device_id': device_id,
        'device_name': device_name,
        'session_id': session_id,
        'name': acc.get('name', ''),
        'app': 'TNDragonNET',
        'last_seen': now_vn().isoformat()
    }
    save_callboss_online(online)
    return jsonify({
        'valid': True,
        'name': acc.get('name', ''),
        'username': username,
        'permission': acc.get('permission', ''),
        'expires_at': acc.get('expires_at', ''),
        'active': True
    }), 200

@app.route('/tndragon-net-heartbeat', methods=['POST'])
def tndragon_net_heartbeat():
    data = request.json or {}
    username = str(data.get('username', '')).strip()
    device_id = str(data.get('device_id', '')).strip()
    device_name = str(data.get('device_name', '')).strip()
    session_id = str(data.get('session_id', '')).strip()
    accounts = build_callboss_account_rows()
    acc = next((a for a in accounts if a.get('username') == username), None)
    if not acc:
        return jsonify({'success': False, 'error': 'not_found'}), 404
    ok, err = is_auto_account_valid(acc)
    if not ok:
        return jsonify({'success': False, 'error': err}), 403
    online = get_callboss_online()
    current = online.get(username) or {'username': username}
    current['device_id'] = device_id
    current['device_name'] = device_name
    current['session_id'] = session_id
    current['name'] = acc.get('name', '')
    current['last_seen'] = now_vn().isoformat()
    current['app'] = 'TNDragonNET'
    online[username] = current
    save_callboss_online(online)
    return jsonify({'success': True}), 200

@app.route('/callboss-heartbeat', methods=['POST'])
def callboss_heartbeat():
    data = request.json or {}
    username = str(data.get('username', '')).strip()
    device_id = str(data.get('device_id', '')).strip()
    device_name = str(data.get('device_name', '')).strip()
    session_id = str(data.get('session_id', '')).strip()
    if not username or not device_id or not session_id:
        return jsonify({'success': False, 'error': 'missing_username_device_or_session'}), 400
    accounts = build_callboss_account_rows()
    acc = next((a for a in accounts if a.get('username') == username), None)
    if not acc:
        return jsonify({'success': False, 'error': 'not_found'}), 404
    if not bool(acc.get('active', True)):
        return jsonify({'success': False, 'error': 'inactive'}), 403
    online = get_callboss_online()
    current = online.get(username)
    if current and current.get('session_id') != session_id:
        return jsonify({'success': False, 'error': 'kicked_by_other_device'}), 409
    online[username] = {
        'username': username,
        'device_id': device_id,
        'device_name': device_name,
        'session_id': session_id,
        'name': acc.get('name', ''),
        'last_seen': now_vn().isoformat()
    }
    save_callboss_online(online)
    return jsonify({'success': True}), 200

@app.route('/callboss-heartbeat-nomac', methods=['POST'])
def callboss_heartbeat_nomac():
    data = request.json or {}
    username = str(data.get('username', '')).strip()
    device_id = str(data.get('device_id', '')).strip()
    device_name = str(data.get('device_name', '')).strip()
    session_id = str(data.get('session_id', '')).strip()
    if not username:
        return jsonify({'success': False, 'error': 'missing_username'}), 400
    accounts = build_callboss_account_rows()
    acc = next((a for a in accounts if a.get('username') == username), None)
    if not acc:
        return jsonify({'success': False, 'error': 'not_found'}), 404
    if not bool(acc.get('active', True)):
        return jsonify({'success': False, 'error': 'inactive'}), 403
    if session_id:
        online = get_callboss_nomac_online()
        online[session_id] = {
            'username': username,
            'device_id': device_id,
            'device_name': device_name,
            'session_id': session_id,
            'name': acc.get('name', ''),
            'last_seen': now_vn().isoformat()
        }
        save_callboss_nomac_online(online)
    return jsonify({'success': True, 'no_limit': True}), 200

@app.route('/callboss-logout-nomac', methods=['POST'])
def callboss_logout_nomac():
    data = request.json or {}
    session_id = str(data.get('session_id', '')).strip()
    if session_id:
        online = get_callboss_nomac_online()
        online.pop(session_id, None)
        save_callboss_nomac_online(online)
    return jsonify({'success': True}), 200

@app.route('/callboss-logout', methods=['POST'])
def callboss_logout():
    data = request.json or {}
    username = str(data.get('username', '')).strip()
    device_id = str(data.get('device_id', '')).strip()
    session_id = str(data.get('session_id', '')).strip()
    online = get_callboss_online()
    current = online.get(username)
    if current and (
        (session_id and current.get('session_id') == session_id)
        or (not session_id and device_id and current.get('device_id') == device_id)
        or (not session_id and not device_id)
    ):
        online.pop(username, None)
        save_callboss_online(online)
    return jsonify({'success': True}), 200

@app.route('/callboss-accounts', methods=['GET'])
def list_callboss_accounts():
    return jsonify(build_callboss_account_rows())

@app.route('/callboss-accounts', methods=['POST'])
def add_callboss_account():
    data = request.json or {}
    username = str(data.get('username', '')).strip()
    password = str(data.get('password', '')).strip()
    name = str(data.get('name', '')).strip()
    permission = str(data.get('permission', '')).strip().upper()
    expires_at = str(data.get('expires_at') or '2099-12-31').strip()
    if len(expires_at) == 10:
        expires_at += 'T23:59:59'
    if not username or not password:
        return jsonify({'error': 'Thiếu tài khoản hoặc mật khẩu'}), 400
    accounts = build_callboss_account_rows()
    if any(a.get('username') == username for a in accounts):
        return jsonify({'error': 'Tài khoản CallBossNet đã tồn tại'}), 400
    new_acc = {
        'id': len(accounts) + 1,
        'name': name,
        'username': username,
        'password': password,
        'permission': permission,
        'expires_at': expires_at,
        'active': bool(data.get('active', True)),
        'created_at': now_vn().isoformat()
    }
    accounts.append(new_acc)
    save_callboss_accounts(accounts)
    return jsonify(new_acc), 201

@app.route('/callboss-accounts/<username>/active', methods=['POST'])
def set_callboss_account_active(username):
    data = request.json or {}
    accounts = build_callboss_account_rows()
    for a in accounts:
        if a.get('username') == username:
            a['active'] = bool(data.get('active', True))
            save_callboss_accounts(accounts)
            return jsonify({'success': True, 'active': a['active']})
    return jsonify({'error': 'not_found'}), 404

@app.route('/callboss-accounts/<username>/kick', methods=['POST'])
def kick_callboss_account(username):
    online = get_callboss_online()
    online.pop(username, None)
    save_callboss_online(online)
    nomac_online = {
        sid: info
        for sid, info in get_callboss_nomac_online().items()
        if info.get('username') != username
    }
    save_callboss_nomac_online(nomac_online)
    return jsonify({'success': True})

@app.route('/callboss-accounts/<username>', methods=['DELETE'])
def delete_callboss_account(username):
    accounts = [a for a in build_callboss_account_rows() if a.get('username') != username]
    for i, a in enumerate(accounts, start=1):
        a['id'] = i
    save_callboss_accounts(accounts)
    online = get_callboss_online()
    online.pop(username, None)
    save_callboss_online(online)
    nomac_online = {
        sid: info
        for sid, info in get_callboss_nomac_online().items()
        if info.get('username') != username
    }
    save_callboss_nomac_online(nomac_online)
    return jsonify({'success': True})

@app.route('/room-info', methods=['GET'])
def list_room_info():
    return jsonify(build_room_info_rows())

@app.route('/room-info/<machine_id>', methods=['GET'])
def get_room_info(machine_id):
    info = next((r for r in build_room_info_rows() if r.get('machine_id') == machine_id), None)
    if not info:
        return jsonify({'error': 'not_found'}), 404
    return jsonify(info)

@app.route('/room-info/<machine_id>', methods=['DELETE'])
def delete_room_info(machine_id):
    machine_id = str(machine_id or '').strip()
    rooms = load_room_info()
    rooms.pop(machine_id, None)
    save_room_info(rooms)
    return jsonify({'success': True}), 200

@app.route('/room-info', methods=['POST'])
def update_room_info():
    data = request.json or {}
    machine_id = str(data.get('machine_id', '')).strip()
    if not machine_id:
        return jsonify({'error': 'missing_machine_id'}), 400
    rooms = load_room_info()
    current = rooms.get(machine_id, {}) if isinstance(rooms.get(machine_id), dict) else {}
    rooms[machine_id] = {
        'machine_id': machine_id,
        'name': str(data.get('name') or current.get('name') or find_license_name(machine_id) or '').strip(),
        'mode': str(data.get('mode', current.get('mode', ''))).strip()[:40],
        'option': str(data.get('option', data.get('map', current.get('option', '')))).strip()[:60],
        'level': str(data.get('level', current.get('level', ''))).strip()[:10],
        'change_level_enabled': bool(data.get('change_level_enabled', current.get('change_level_enabled', False))),
        'change_level_minutes': str(data.get('change_level_minutes', current.get('change_level_minutes', ''))).strip()[:10],
        'change_level_target': str(data.get('change_level_target', current.get('change_level_target', ''))).strip()[:10],
        'tudo': str(data.get('tudo', current.get('tudo', ''))).strip()[:10],
        'kenh': str(data.get('kenh', current.get('kenh', ''))).strip()[:10],
        'phong': str(data.get('phong', current.get('phong', ''))).strip()[:10],
        'password': str(data.get('password', current.get('password', ''))).strip()[:30],
        'status': str(data.get('status', current.get('status', ''))).strip()[:40],
        'device_id': str(data.get('device_id', current.get('device_id', ''))).strip(),
        'device_name': str(data.get('device_name', current.get('device_name', ''))).strip(),
        'zalo_notified_at': str(current.get('zalo_notified_at', '')).strip(),
        'updated_at': now_vn().isoformat()
    }
    record = rooms[machine_id]
    is_new_session = not current.get('zalo_notified_at')
    if is_new_session and notify_zalo_room_started(record):
        record['zalo_notified_at'] = now_vn().isoformat()
    save_room_info(rooms)
    return jsonify({'success': True, **record}), 200

@app.route('/files', methods=['GET'])
def list_files():
    return jsonify(get_files_info())

@app.route('/files/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'Không có file'}), 400
    file = request.files['file']
    if not file.filename or not allowed_file(file.filename):
        return jsonify({'error': 'Chỉ chấp nhận file .zip'}), 400
    filename = secure_filename(file.filename)
    file.save(os.path.join(UPLOAD_FOLDER, filename))
    return jsonify({'success': True, 'filename': filename, 'url': f'/files/{filename}/download'}), 200

@app.route('/files/<filename>/download', methods=['GET'])
def download_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename, as_attachment=True)

@app.route('/files/<filename>', methods=['DELETE'])
def delete_file(filename):
    filepath = os.path.join(UPLOAD_FOLDER, secure_filename(filename))
    if os.path.exists(filepath):
        os.remove(filepath)
        return jsonify({'success': True})
    return jsonify({'error': 'Không tìm thấy file'}), 404

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=5000)
