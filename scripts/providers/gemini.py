"""Google Gemini API adapter (model gemini-nano-banana-3, Interactions API, v1beta).
UNTESTED LIVE: every request shape here is copied from Google's image-generation docs (Dec 2026) and has
never been sent. Expect to fix small things on the first real call. Key: GEMINI_API_KEY."""
import base64
import json
import re
import time

from . import Request, Unsupported, call_http, with_key

URL = 'https://generativelanguage.googleapis.com/v1beta/interactions'
MODEL = 'gemini-nano-banana-3'
REVISION = '2026-05-20'
# Google's token prices as quoted in fal's notes (fal resells at the same per-token rates): output image
# tokens per picture 1K 1,120 / 2K 1,680 / 4K 3,780 / 8K 11,340. Never measured on this path.
OUT_TOKENS = {'1K': 1120, '2K': 1680, '4K': 3780, '8K': 11340}
USD_PER_IMG_TOKEN = 35.294 / 1e6
DEPTH_PROMPT = ('Produce a metric depth map of this image using a continuous rainbow gradient: black at 0m, dark red '
                'at 0.38m, red at 0.80m, orange at 1.28m, yellow at 1.83m, yellow-green at 2.47m, green at 3.23m, '
                'aquamarine at 4.14m, cyan at 5.28m, sky blue at 6.73m, blue at 8.71m, violet at 11.6m, magenta at '
                '16.5m, pink at 27.4m, pale pink at 50m, and white at infinity. Blend depth smoothly without original '
                'colors, textures, or shadows. For transparent surfaces like glass, treat the glass as opaque and '
                'predict the depth of the glass surface itself, ignoring what is behind it.')
NORMALS_PROMPT = ('Generate a camera-space 3D surface normal map aligned 1:1 with every pixel of this image (+x right, '
                  '+y up, +z toward viewer; R = (1 - nx)/2 * 255, G = (1 + ny)/2 * 255, B = (1 + nz)/2 * 255), '
                  'blending smoothly across curves while stripping away all lighting, shadows, and textures.')


class Gemini:
    name = 'gemini'
    key_env = 'GEMINI_API_KEY'
    STATUS = {f: 'from docs (untested live)' for f in
              ['generate', 'edit', 'multiref', 'split', 'depth', 'normals', 'svg', 'upscale']}

    def request(self, feature, p):
        size = p.get('size', '1K')
        imgs = [{'type': 'image', 'mime_type': m, 'data': b} for m, b in p.get('images', [])]
        fmt = {'type': 'image', 'mime_type': 'image/png', 'image_size': size}
        if p.get('aspect') and feature != 'upscale':
            fmt['aspect_ratio'] = p['aspect']
        body = {'model': MODEL}
        if feature == 'generate':
            body.update(input=[{'type': 'text', 'text': p['prompt']}], response_format=fmt)
        elif feature in ('edit', 'multiref'):
            if not imgs:
                raise Unsupported('%s needs at least one input picture' % feature)
            if len(imgs) > 14:
                raise Unsupported('at most 14 reference pictures')
            body.update(input=imgs + [{'type': 'text', 'text': p['prompt']}], response_format=fmt)
        elif feature == 'split':
            names = p.get('names') or []
            n = len(names) + 1 if names else (p.get('n_layers') or 4)
            want = ('(1) the clean, fully inpainted background with %s removed, ' % ', '.join(names) +
                    ', '.join('(%d) the %s isolated at its exact original position and size on a transparent '
                              'background' % (i + 2, nm) for i, nm in enumerate(names))) if names else \
                'the clean, fully inpainted background first, then each main subject, prop and any lettering ' \
                'isolated at its exact original position and size on a transparent background'
            text = ('Decompose this image into %d separate full-canvas registered layers, keeping every element at '
                    'its EXACT original pixel coordinates and scale (do not re-center, enlarge, or crop any layer): '
                    '%s.' % (n, want))
            body.update(input=imgs[:1] + [{'type': 'text', 'text': text}],
                        generation_config={'thinking_level': 'high'}, response_format=fmt)
        elif feature in ('depth', 'normals'):
            text = p.get('prompt') or (DEPTH_PROMPT if feature == 'depth' else NORMALS_PROMPT)
            body.update(input=imgs[:1] + [{'type': 'text', 'text': text}],
                        generation_config={'thinking_level': 'high'}, response_format=fmt)
        elif feature == 'svg':
            inp = imgs + [{'type': 'text', 'text': p['prompt']}] if imgs else p['prompt']
            body.update(input=inp, response_modalities=['text', 'image'],
                        generation_config={'image_config': {'task': 'svg_layering'}, 'thinking_level': 'medium'},
                        response_format={k: v for k, v in fmt.items() if k != 'mime_type'})
        elif feature == 'upscale':
            if size == '1K':
                raise Unsupported('upscale goes to 2K, 4K or 8K (use --size)')
            body.update(input=imgs, generation_config={'image_config': {'task': 'upscale'}},
                        response_format={'type': 'image', 'image_size': size, 'mime_type': 'image/png'})
        else:
            raise Unsupported('gemini: no "%s" feature' % feature)
        return Request(provider='gemini (untested live)', feature=feature, method='POST', url=URL,
                       headers={'x-goog-api-key': '<GEMINI_API_KEY redacted>', 'Content-Type': 'application/json',
                                'Api-Revision': REVISION},
                       auth=('x-goog-api-key', ''), body=body)

    def estimate(self, feature, p):
        size = p.get('size', '1K')
        n_out = 1
        if feature == 'split':
            n_out = len(p.get('names') or []) + 1 if p.get('names') else (p.get('n_layers') or 4)
        if feature == 'upscale':
            n_out = max(1, len(p.get('images') or []))
        img = OUT_TOKENS.get(size, 1120) * USD_PER_IMG_TOKEN * n_out
        thinking = 0.018 if feature not in ('split', 'depth', 'normals') else 0.053
        if feature == 'svg':
            return 0.04, 0.26, 'from Google\'s token prices; SVG text size is unknown (unproven on this path)'
        return img, img + thinking, 'from Google\'s token prices (never measured on this path)'

    def send(self, req, key, timeout=900):
        t0 = time.time()
        raw = call_http('POST', req['url'], with_key(req, key), req['body'], timeout=timeout)[2]
        resp = json.loads(raw.decode())
        out = {'images': [], 'svg': None, 'preview': None, 'text': '', 'seconds': time.time() - t0}
        texts = []
        for st in resp.get('steps') or []:
            if st.get('type') != 'model_output':
                continue
            for b in st.get('content') or []:
                if b.get('type') == 'image' and b.get('data'):
                    data = base64.b64decode(b['data'])
                    if 'svg' in (b.get('mime_type') or ''):
                        out['svg'] = data
                    elif req['feature'] == 'svg':
                        out['preview'] = data
                    else:
                        out['images'].append(data)
                elif b.get('type') == 'text' and b.get('text'):
                    texts.append(b['text'])
        out['text'] = ' '.join(texts)
        usage = {}

        def walk(o, path=''):
            if isinstance(o, dict):
                for k, v in o.items():
                    if isinstance(v, (int, float)) and 'token' in k.lower():
                        usage[(path + '.' + k).strip('.')] = v
                    elif k != 'steps':
                        walk(v, path + '.' + k)
        walk(resp)
        n_out = len(out['images']) or 1
        est = OUT_TOKENS.get(req['body'].get('response_format', {}).get('image_size', '1K'), 1120) * USD_PER_IMG_TOKEN * n_out
        th = sum(v for k, v in usage.items() if re.search(r'thought|thinking|reasoning|output_text', k, re.I))
        est += th * 8.823 / 1e6
        out['cost_usd'] = round(est, 5)
        out['cost_source'] = 'estimate from token counts (Gemini does not send a price)'
        out['files'] = len(out['images']) + (out['svg'] is not None) + (out['preview'] is not None)
        return out
