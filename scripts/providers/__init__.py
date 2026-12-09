"""Provider adapters for Nano Banana 3, behind one small interface.

Every adapter (one file in this folder) is a class with:
  name        short name used on the command line and in the config file
  key_env     the environment variable that holds its key (default key location)
  STATUS      {feature: 'proven' | 'from docs' | 'template' | 'not available'}
  request(feature, p)  -> Request   build the exact HTTP request (key left out); raise Unsupported if missing
  send(req, key)       -> Result    make the call and turn the answer into one common shape
  estimate(feature, p) -> (low_usd, high_usd, note)

Features: generate, edit, multiref, split, depth, normals, svg, upscale.
p (the parameters) is a dict: prompt, images [(mime, base64)], size, aspect, n_layers, names, thinking.

Adding a provider = one new file with one class, plus one line in ADAPTERS below.
Keys are read from an environment variable or a private file outside the repo; they are never printed,
logged or written by this code. The config file holds the provider name and WHERE the key is, never the key.
"""
import base64
import csv
import datetime as dt
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.request

FEATURES = ['generate', 'edit', 'multiref', 'split', 'depth', 'normals', 'svg', 'upscale']
FEATURE_TEXT = {
    'generate': 'make a picture from words',
    'edit': 'change one picture with words',
    'multiref': 'one new picture from several reference pictures',
    'split': 'split a picture into 3-6 full-canvas layers',
    'depth': 'metric depth map of a picture',
    'normals': 'surface normals map of a picture',
    'svg': 'layered SVG with live text',
    'upscale': 'enlarge a picture to 2K/4K/8K',
}
FX_INR = 90                       # rupees per US dollar, for cost notes only
SIZES = ['1K', '2K', '4K', '8K']


class Unsupported(Exception):
    """A feature this provider does not expose (or that is not set up). Shown as a plain message."""


class Request(dict):
    """{'provider', 'feature', 'method', 'url', 'headers', 'body', 'auth': (header, prefix)}."""


def config_dir():
    return os.path.expanduser(os.environ.get('NB3_CONFIG_DIR', '~/.config/nano-banana-3'))


def config_path():
    return os.path.join(config_dir(), 'config.json')


def load_config():
    p = config_path()
    if os.path.exists(p):
        try:
            return json.load(open(p))
        except Exception:
            return {}
    return {}


def save_config(cfg):
    """Write the private config (provider name + key LOCATION). Refuses anything that looks like a key."""
    for k, v in cfg.items():
        if isinstance(v, str) and k not in ('provider', 'key_env', 'key_file', 'custom_file') :
            raise ValueError('config field %s is not allowed' % k)
    d = config_dir()
    os.makedirs(d, exist_ok=True)
    os.chmod(d, 0o700)
    p = config_path()
    with open(p, 'w') as f:
        json.dump(cfg, f, indent=1)
    os.chmod(p, 0o600)
    return p


def default_key_files():
    if os.environ.get('NB3_KEY_FILES') is not None:          # tests and dry runs can point this elsewhere
        return [f for f in os.environ['NB3_KEY_FILES'].split(':') if f]
    return ['~/.config/nano-banana-3/.env', '~/.config/fal/.env']


def read_key(name, key_file=None):
    """The key named `name`: from the environment, else from key_file, else from the default private files."""
    k = os.environ.get(name, '').strip()
    if k:
        return k
    files = ([key_file] if key_file else []) + default_key_files()
    for f in files:
        f = os.path.expanduser(f)
        if not os.path.isfile(f):
            continue
        for line in open(f):
            m = re.match(r'\s*(?:export\s+)?' + re.escape(name) + r'\s*=\s*(.*)\s*$', line)
            if m and m.group(1).strip().strip('"').strip("'"):
                return m.group(1).strip().strip('"').strip("'")
    return ''


def adapters():
    from . import fal, gemini, custom
    return {'fal': fal.Fal, 'gemini': gemini.Gemini, 'custom': custom.Custom}


def get(name):
    A = adapters()
    if name not in A:
        raise Unsupported('unknown provider "%s" (known: %s)' % (name, ', '.join(A)))
    return A[name]()


def choose(flag='auto', dry_run=False):
    """The provider to use: the --provider flag, else the saved config, else whichever key is present
    (fal first). Returns (adapter or None, why)."""
    if flag and flag != 'auto':
        return get(flag), 'chosen with --provider'
    cfg = load_config()
    if cfg.get('provider'):
        return get(cfg['provider']), 'from %s' % config_path()
    for n in ('fal', 'gemini'):
        a = get(n)
        if read_key(a.key_env):
            return a, '%s found' % a.key_env
    if dry_run:
        return get('fal'), 'no key found; dry run shows the fal request'
    return None, 'no provider set up and no key found'


def key_for(adapter):
    cfg = load_config()
    same = cfg.get('provider') == adapter.name
    env = cfg.get('key_env') if same and cfg.get('key_env') else adapter.key_env
    k = read_key(env, cfg.get('key_file') if same else None)
    if not k:
        raise Unsupported('no key for %s: set the environment variable %s, or put %s=<your key> in a private '
                          'file outside this folder (for example ~/.config/nano-banana-3/.env) and run '
                          '"scripts/nb3 provider set %s --key-file <that file>". Nothing was sent.'
                          % (adapter.name, env, env, adapter.name))
    return k


# ---------------------------------------------------------------- network (tests replace http)
def _ssl_context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    if os.path.exists('/etc/ssl/cert.pem'):      # python.org builds on macOS ship without CA certs
        return ssl.create_default_context(cafile='/etc/ssl/cert.pem')
    return ssl.create_default_context()


def http(method, url, headers=None, body=None, timeout=120):
    """(status, headers, bytes). The only function that touches the network."""
    req = urllib.request.Request(url, method=method, headers=headers or {},
                                 data=json.dumps(body).encode() if body is not None else None)
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as r:
        return r.status, dict(r.headers), r.read()


def call_http(method, url, headers=None, body=None, timeout=120):
    """http() looked up at call time, so tests can replace providers.http."""
    return sys.modules[__name__].http(method, url, headers, body, timeout)


def file_bytes(file_obj):
    """Bytes of a returned file: a dict with 'url', a data URI, or an https URL."""
    url = file_obj['url'] if isinstance(file_obj, dict) else file_obj
    if url.startswith('data:'):
        return base64.b64decode(url.split(',', 1)[1])
    return call_http('GET', url, timeout=300)[2]


# ---------------------------------------------------------------- the cost gate (every adapter, every feature)
def shorten(o):
    if isinstance(o, dict):
        return {k: shorten(v) for k, v in o.items()}
    if isinstance(o, list):
        return [shorten(v) for v in o]
    if isinstance(o, str) and o.startswith('data:') and len(o) > 80:
        return o[:40] + '...(%d characters of picture data)' % len(o)
    if isinstance(o, str) and len(o) > 2000 and re.fullmatch(r'[A-Za-z0-9+/=\s]+', o[:200]):
        return o[:24] + '...(%d characters of base64 picture data)' % len(o)
    return o


def gate(req, est, what, size, dry_run=False, yes=False, say=print):
    """Print what would be paid for. --dry-run: print the exact request (key redacted) and exit 0.
    Otherwise need --yes, or a typed y in a terminal. Returns only when the call may go ahead."""
    lo, hi, note = est
    say('')
    say('PAID CALL: nothing has been sent yet.')
    say('  provider : %s' % req['provider'])
    say('  feature  : %s (%s)' % (req['feature'], what))
    say('  endpoint : %s' % req['url'])
    say('  size     : %s' % size)
    if lo is None:
        say('  cost     : unknown (%s)' % note)
    else:
        say('  cost     : about ₹%.0f-%.0f ($%.2f-%.2f) per call; %s' % (lo * FX_INR, hi * FX_INR, lo, hi, note))
    if dry_run:
        say('\n--dry-run: the exact request that would be sent (key redacted, picture data shortened):')
        say('%s %s' % (req['method'], req['url']))
        for k, v in req['headers'].items():
            say('%s: %s' % (k, v))
        say(json.dumps(shorten(req['body']), indent=1, ensure_ascii=False))
        if req.get('then'):
            say('then: ' + req['then'])
        say('\ndry run: nothing was sent, nothing was charged.')
        sys.exit(0)
    if yes:
        say('  --yes given: making the call.')
        return
    if sys.stdin.isatty():
        a = input('Make this paid call? Type y to go on, anything else to stop: ').strip().lower()
        if a in ('y', 'yes'):
            return
        raise SystemExit('stopped: nothing was sent.')
    print('ERROR: add --yes to make this paid call (or --dry-run to see the request). Nothing was sent.',
          file=sys.stderr)
    sys.exit(2)


def with_key(req, key):
    """The headers with the real key filled in (used only inside send())."""
    h = dict(req['headers'])
    name, prefix = req['auth']
    h[name] = prefix + key
    return h


def cost_log(path, row):
    """One line per paid call (no keys, no request ids)."""
    fields = ['time', 'provider', 'feature', 'endpoint', 'size', 'files_returned', 'cost_usd', 'cost_source',
              'seconds', 'status']
    new = not os.path.exists(path)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'a', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new:
            w.writeheader()
        row = dict(row, time=dt.datetime.now().isoformat(timespec='seconds'))
        w.writerow({k: row.get(k, '') for k in fields})


def run(adapter, feature, p, args, log_path, what=None, say=print):
    """Build -> gate -> key -> send -> log. Returns the common Result dict.
    Result = {'images': [bytes], 'svg': bytes|None, 'preview': bytes|None, 'text': str,
              'cost_usd': float|None, 'cost_source': str, 'seconds': float, 'files': int}"""
    req = adapter.request(feature, p)                         # raises Unsupported before anything is printed
    dry = getattr(args, 'dry_run', False)
    key = None if dry else key_for(adapter)                    # no key: stop before asking about money
    gate(req, adapter.estimate(feature, p), what or FEATURE_TEXT[feature], p.get('size', ''),
         dry_run=dry, yes=getattr(args, 'yes', False), say=say)
    say('calling %s %s ...' % (adapter.name, feature))
    row = {'provider': adapter.name, 'feature': feature, 'endpoint': req['url'], 'size': p.get('size', '')}
    try:
        res = adapter.send(req, key, timeout=getattr(args, 'timeout', 900))
    except urllib.error.HTTPError as e:
        detail = e.read()[:500].decode(errors='replace')
        cost_log(log_path, dict(row, status='http %d' % e.code, cost_source='error: check your dashboard'))
        raise Unsupported('%s answered HTTP %d: %s' % (adapter.name, e.code, detail))
    except Unsupported:
        raise
    except Exception as e:
        cost_log(log_path, dict(row, status='error: %s' % str(e)[:100], cost_source='unknown: check your dashboard'))
        raise Unsupported('%s call failed: %s' % (adapter.name, e))
    cost_log(log_path, dict(row, status='ok', files_returned=res['files'], seconds=round(res['seconds']),
                            cost_usd='' if res['cost_usd'] is None else round(res['cost_usd'], 5),
                            cost_source=res['cost_source']))
    c = res['cost_usd']
    say('%s answered in %.0f s with %d file(s); cost %s' % (adapter.name, res['seconds'], res['files'],
        'not reported (%s)' % res['cost_source'] if c is None else '$%.4f (about ₹%.1f, %s)' % (c, c * FX_INR, res['cost_source'])))
    return res


def to_input(path, max_side=1536, fmt='JPEG'):
    """A local picture as (mime, base64), EXIF-upright RGB, longest side at most max_side."""
    from io import BytesIO
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(path))
    keep_alpha = fmt == 'PNG' and im.mode in ('RGBA', 'LA', 'P')
    im = im.convert('RGBA' if keep_alpha else 'RGB')
    if max_side and max(im.size) > max_side:
        s = max_side / max(im.size)
        im = im.resize((round(im.size[0] * s), round(im.size[1] * s)), Image.LANCZOS)
    bio = BytesIO()
    if fmt == 'JPEG':
        im.save(bio, 'JPEG', quality=92)
        return 'image/jpeg', base64.b64encode(bio.getvalue()).decode(), im.size
    im.save(bio, 'PNG')
    return 'image/png', base64.b64encode(bio.getvalue()).decode(), im.size


ASPECTS = ['21:9', '16:9', '3:2', '4:3', '5:4', '1:1', '4:5', '3:4', '2:3', '9:16', '4:1', '1:4', '8:1', '1:8']


def nearest_aspect(W, H):
    import math
    r = W / H
    return min(ASPECTS, key=lambda a: abs(math.log(r / (int(a.split(':')[0]) / int(a.split(':')[1])))))


def status_table():
    """Markdown table of every adapter's features (the same table is in the README)."""
    A = adapters()
    rows = ['| Feature | ' + ' | '.join(A) + ' |', '|---|' + '---|' * len(A)]
    for f in FEATURES:
        rows.append('| %s | %s |' % (f, ' | '.join(A[n].STATUS.get(f, 'not available') for n in A)))
    return '\n'.join(rows)
