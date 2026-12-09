"""fal.ai adapter. Request shapes copied from calls that were run live in December 2026 (see the README
table); 'upscale' is built from fal's docs only. Key: FAL_KEY. Queue API: submit, poll, read result."""
import json
import time

from . import Request, Unsupported, call_http, file_bytes, with_key

QUEUE = 'https://queue.fal.run/'
ENDPOINTS = {
    'generate': 'google/nano-banana-3',
    'edit': 'google/nano-banana-3/edit',
    'multiref': 'google/nano-banana-3/edit',
    'split': 'google/nano-banana-3/layer-decomposition',
    'depth': 'google/nano-banana-3/dense-perception',
    'normals': 'google/nano-banana-3/dense-perception',
    'svg': 'google/nano-banana-3/svg-layering',
    'upscale': 'google/nano-banana-3/upsample',
}
# Real billed cost per call in USD (fal billing header, $1 per unit), (low, high) by size. 'x' = extrapolated.
COST = {
    'generate': {'1K': (0.042, 0.056), '2K': (0.067, 0.067), '8K': (0.416, 0.416)},
    'edit': {'1K': (0.049, 0.085), '2K': (0.066, 0.215)},
    'multiref': {'2K': (0.122, 0.122)},
    'split': {3: (0.15, 0.22), 4: (0.195, 0.248), 5: (0.242, 0.271), 6: (0.28, 0.35)},
    'depth': {'1K': (0.131, 0.131), '2K': (0.162, 0.162)},
    'normals': {'2K': (0.136, 0.136)},
    'svg': {'1K': (0.101, 0.158)},
}
SECONDS = {'generate': '13-19 s (8K: 44 s)', 'edit': '19-106 s', 'multiref': '33 s with 10 references',
           'split': '50-93 s', 'depth': '49-62 s', 'normals': '58 s', 'svg': '55-65 s', 'upscale': 'not measured'}
PER_IMAGE_OUT = {'1K': 0.0395, '2K': 0.0593, '4K': 0.1334, '8K': 0.4002}    # from fal's token prices (docs)


class Fal:
    name = 'fal'
    key_env = 'FAL_KEY'
    STATUS = {'generate': 'proven', 'edit': 'proven', 'multiref': 'proven (10 references)', 'split': 'proven',
              'depth': 'proven', 'normals': 'proven', 'svg': 'proven (from words; a picture as input is unproven)',
              'upscale': 'from docs'}

    def request(self, feature, p):
        if feature not in ENDPOINTS:
            raise Unsupported('fal: no "%s" feature' % feature)
        imgs = ['data:%s;base64,%s' % (m, b) for m, b in p.get('images', [])]
        size = p.get('size', '1K')
        body = {}
        if feature == 'generate':
            body = {'prompt': p['prompt'], 'aspect_ratio': p.get('aspect') or '1:1', 'resolution': size,
                    'thinking_level': p.get('thinking') or 'medium', 'num_images': 1, 'output_format': 'png'}
            if p.get('transparent'):
                body['background'] = 'transparent'
        elif feature in ('edit', 'multiref'):
            if not imgs:
                raise Unsupported('%s needs at least one input picture' % feature)
            if feature == 'edit' and len(imgs) > 2:
                raise Unsupported('edit takes one picture (plus an optional swatch); use multiref for 3 to 14')
            if len(imgs) > 14:
                raise Unsupported('at most 14 reference pictures')
            body = {'image_urls': imgs, 'prompt': p['prompt'], 'aspect_ratio': p.get('aspect') or 'auto',
                    'resolution': size, 'thinking_level': p.get('thinking') or 'medium', 'num_images': 1,
                    'output_format': 'png'}
            if p.get('transparent'):
                body['background'] = 'transparent'
        elif feature == 'split':
            names = p.get('names') or []
            body = {'image_url': imgs[0]}
            if names:
                body['layers'] = (['Layer 0: the background with %s removed and the area behind them fully '
                                   'inpainted' % ', '.join(names)] +
                                  ['%s, at its exact original position and size' % nm for nm in names])
            else:
                body['num_layers'] = p.get('n_layers') or 4
            body.update({'prompt': 'Keep every element at its EXACT original pixel coordinates and scale. Do not '
                                   're-center, enlarge or crop any layer. Do not change any face.',
                         'aspect_ratio': p.get('aspect') or 'auto', 'resolution': size, 'thinking_level': 'high'})
        elif feature in ('depth', 'normals'):
            body = {'image_url': imgs[0], 'task': 'metric_depth' if feature == 'depth' else 'surface_normals',
                    'prompt': p.get('prompt') or ('Treat windows and glass as opaque surfaces. Keep edges sharp and '
                                                  'aligned 1:1 with every pixel.' if feature == 'depth' else
                                                  'Ignore texture and fabric creases; give clean surface orientation '
                                                  'aligned 1:1 with every pixel.'),
                    'aspect_ratio': p.get('aspect') or 'auto', 'resolution': size, 'thinking_level': 'high'}
        elif feature == 'svg':
            body = {'prompt': p['prompt'], 'system_prompt': p.get('system') or (
                'Output a self-contained layered SVG. All text must be real <text>/<tspan> elements with '
                'font-family set; group the illustration, background and text in separate <g> layers.'),
                'aspect_ratio': p.get('aspect') or '2:3', 'resolution': size, 'thinking_level': 'medium'}
            if imgs:
                body['image_urls'] = imgs
        elif feature == 'upscale':
            if size == '1K':
                raise Unsupported('upscale goes to 2K, 4K or 8K (use --size)')
            body = {'image_urls': imgs, 'resolution': size, 'output_format': 'png'}
        body['sync_mode'] = True        # files come back inline and are not kept in fal's request history
        return Request(provider='fal', feature=feature, method='POST', url=QUEUE + ENDPOINTS[feature],
                       headers={'Authorization': 'Key <FAL_KEY redacted>', 'Content-Type': 'application/json'},
                       auth=('Authorization', 'Key '), body=body,
                       then='GET <status_url> every 3 s until COMPLETED, then GET <response_url> and save the files.')

    def estimate(self, feature, p):
        size = p.get('size', '1K')
        if feature == 'split':
            n = max(3, min(6, len(p.get('names') or []) + 1 if p.get('names') else p.get('n_layers') or 4))
            lo, hi = COST['split'][n]
            note = 'measured at 1K with 4-5 layers' if n in (4, 5) else 'extrapolated (unproven)'
            if size != '1K':
                lo, hi, note = lo * 1.2, hi * 1.6, 'estimate for %s (unproven; only 1K was measured)' % size
            return lo, hi, '%s, %s' % (note, SECONDS['split'])
        table = COST.get(feature, {})
        if size in table:
            lo, hi = table[size]
            return lo, hi, 'measured on real calls, %s' % SECONDS[feature]
        n_in = max(1, len(p.get('images') or []))
        est = PER_IMAGE_OUT.get(size, 0.06) * (n_in if feature == 'upscale' else 1) + 0.002 * n_in
        return est, est * 1.6, 'estimate from fal\'s token prices (unproven, not measured)'

    def send(self, req, key, timeout=900, poll=3.0):
        hdr = with_key(req, key)
        t0 = time.time()
        sub = json.loads(call_http('POST', req['url'], hdr, req['body'])[2])
        if 'status_url' not in sub or 'response_url' not in sub:
            raise RuntimeError('unexpected answer from the fal queue: %s' % str(sub)[:300])
        while True:
            s = json.loads(call_http('GET', sub['status_url'], hdr)[2]).get('status')
            if s == 'COMPLETED':
                break
            if s not in ('IN_QUEUE', 'IN_PROGRESS', None):
                raise RuntimeError('fal status: %s' % s)
            if time.time() - t0 > timeout:
                raise TimeoutError('no result after %d s (check your fal dashboard)' % timeout)
            time.sleep(poll)
        _, rh, raw = call_http('GET', sub['response_url'], hdr, timeout=600)
        res = json.loads(raw)
        units = {k.lower(): v for k, v in rh.items()}.get('x-fal-billable-units')
        out = {'images': [], 'svg': None, 'preview': None, 'text': res.get('description') or '',
               'cost_usd': float(units) if units is not None else None,        # Nano Banana 3: $1 per unit
               'cost_source': 'fal billing header' if units is not None else 'not reported by fal',
               'seconds': time.time() - t0}
        for f in res.get('layers') or res.get('images') or []:
            out['images'].append(file_bytes(f))
        if res.get('image'):
            out['images'].append(file_bytes(res['image']))
        if res.get('svg'):
            out['svg'] = file_bytes(res['svg'])
        if res.get('preview_image'):
            out['preview'] = file_bytes(res['preview_image'])
        out['files'] = len(out['images']) + (out['svg'] is not None) + (out['preview'] is not None)
        return out
