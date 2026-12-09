"""Custom adapter: a TEMPLATE for any other host that serves Nano Banana 3 with fal-style request bodies.
Nothing here has been run against a real host.

Set it up with a private JSON file outside the repo (default ~/.config/nano-banana-3/custom.json; a filled-in
example is references/custom-provider.example.json):
  base_url     e.g. "https://api.example.com/v1/"
  key_env      the environment variable (or key-file line) that holds the key, e.g. "MYHOST_KEY"
  auth_header  e.g. "Authorization";  auth_prefix e.g. "Bearer " or "Key "
  mode         "sync" (POST returns the result) or "fal-queue" (POST returns status_url / response_url)
  endpoints    {feature: path after base_url}. A feature that is not listed is "not available".
  cost_usd     optional {feature: [low, high]} from YOUR host's price page; otherwise the cost shows as unknown
Bodies are the fal shapes (see fal.py). If your host wants other field names, copy fal.py to a new file
and change request() and send(): that is the whole job of adding a provider.
"""
import json
import os
import time

from . import Request, Unsupported, call_http, config_dir, file_bytes, load_config, with_key
from .fal import Fal


def custom_file():
    return os.path.expanduser(load_config().get('custom_file') or os.path.join(config_dir(), 'custom.json'))


class Custom:
    name = 'custom'
    STATUS = {f: 'template (set it up in custom.json)' for f in
              ['generate', 'edit', 'multiref', 'split', 'depth', 'normals', 'svg', 'upscale']}

    def __init__(self):
        p = custom_file()
        self.cfg = json.load(open(p)) if os.path.exists(p) else None
        self.key_env = (self.cfg or {}).get('key_env', 'NB3_CUSTOM_KEY')

    def _need(self, feature):
        if self.cfg is None:
            raise Unsupported('the custom provider is not set up: copy references/custom-provider.example.json to '
                              '%s and fill in your host (base_url, auth_header, endpoints).' % custom_file())
        if feature not in (self.cfg.get('endpoints') or {}):
            raise Unsupported('custom provider: "%s" is not available (no endpoint for it in %s)' % (feature, custom_file()))

    def request(self, feature, p):
        self._need(feature)
        req = Fal().request(feature, p)
        hdr, pre = self.cfg.get('auth_header', 'Authorization'), self.cfg.get('auth_prefix', 'Bearer ')
        req.update(provider='custom (template, untested)', url=self.cfg['base_url'].rstrip('/') + '/' +
                   self.cfg['endpoints'][feature].lstrip('/'),
                   headers={hdr: pre + '<%s redacted>' % self.key_env, 'Content-Type': 'application/json'},
                   auth=(hdr, pre))
        if self.cfg.get('mode', 'sync') == 'sync':
            req['then'] = 'read the files from the answer (fal-style fields: images / layers / image / svg).'
        return req

    def estimate(self, feature, p):
        c = (self.cfg or {}).get('cost_usd', {}).get(feature)
        if c:
            return c[0], c[1], 'from your custom.json (not checked by this skill)'
        return None, None, 'your host\'s price is not set in custom.json: check its price page first'

    def send(self, req, key, timeout=900):
        if self.cfg.get('mode', 'sync') == 'fal-queue':
            return Fal().send(req, key, timeout=timeout)
        t0 = time.time()
        res = json.loads(call_http('POST', req['url'], with_key(req, key), req['body'], timeout=timeout)[2])
        out = {'images': [file_bytes(f) for f in (res.get('layers') or res.get('images') or [])],
               'svg': file_bytes(res['svg']) if res.get('svg') else None,
               'preview': file_bytes(res['preview_image']) if res.get('preview_image') else None,
               'text': res.get('description') or '', 'cost_usd': None, 'cost_source': 'not reported',
               'seconds': time.time() - t0}
        if res.get('image'):
            out['images'].append(file_bytes(res['image']))
        out['files'] = len(out['images']) + (out['svg'] is not None) + (out['preview'] is not None)
        return out
