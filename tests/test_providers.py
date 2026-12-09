"""Offline tests: no network, no key, no cost. Run: scripts/test.sh  (or python -m unittest discover tests)

The fal answers below are MOCKS. Their shape is copied from saved real fal results (Dec 2026):
  queue submit -> {request_id, status_url, response_url}; status -> {status: IN_PROGRESS | COMPLETED}
  layer-decomposition result -> {"layers": [ImageFile, ...], "description": ""}
  dense-perception result    -> {"image": ImageFile, "task": "metric_depth", "description": ""}
  ImageFile = {url, content_type, file_name, file_size, width, height}; billed cost in header X-Fal-Billable-Units
The layer PNGs are the four layers fal really returned for examples/room/photo.jpg (background LAST, as RGB).
"""
import base64
import contextlib
import glob
import io
import json
import os
import shutil
import sys
import unittest
import warnings

warnings.simplefilter("ignore", ResourceWarning)

import numpy as np
from PIL import Image

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(SKILL, 'scripts'))
WORK = os.path.join(SKILL, '.work', 'test_tmp')
os.makedirs(WORK, exist_ok=True)
os.environ['NB3_CONFIG_DIR'] = os.path.join(WORK, 'config')          # never touch the real config
os.environ['NB3_KEY_FILES'] = os.path.join(WORK, 'no_such_key_file')  # never read a real key file
for k in ('FAL_KEY', 'GEMINI_API_KEY'):
    os.environ.pop(k, None)

import providers  # noqa: E402
import split  # noqa: E402

ROOM = os.path.join(SKILL, 'examples', 'room')
LAYERS = sorted(glob.glob(os.path.join(ROOM, 'fal_layers', '*.png')))
FAKE_KEY = 'test-key-not-real-1234'


def data_uri(path):
    return 'data:image/png;base64,' + base64.b64encode(open(path, 'rb').read()).decode()


def image_file(path):
    im = Image.open(path)
    return {'url': data_uri(path), 'content_type': 'image/png', 'file_name': os.path.basename(path),
            'file_size': None, 'width': im.width, 'height': im.height}


class FakeFal:
    """Plays the fal queue: submit, one IN_PROGRESS, then COMPLETED, then the result."""

    def __init__(self, result, units='0.205878746'):
        self.result, self.units, self.calls, self.polls = result, units, [], 0

    def __call__(self, method, url, headers=None, body=None, timeout=120):
        self.calls.append((method, url, dict(headers or {}), body))
        if method == 'POST':
            return 200, {}, json.dumps({'request_id': 'fake', 'status_url': 'https://queue.test/status',
                                        'response_url': 'https://queue.test/result'}).encode()
        if url.endswith('/status'):
            self.polls += 1
            return 200, {}, json.dumps({'status': 'IN_PROGRESS' if self.polls == 1 else 'COMPLETED'}).encode()
        if url.endswith('/result'):
            return 200, {'X-Fal-Billable-Units': self.units}, json.dumps(self.result).encode()
        raise AssertionError('unexpected request ' + url)


def no_network(*a, **k):
    raise AssertionError('the network was touched')


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            split.main(argv)
        except SystemExit as e:
            code = e.code or 0
    return code, out.getvalue() + err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.real_http = providers.http
        providers.http = no_network
        self.out = os.path.join(WORK, self.id().split('.')[-1])
        shutil.rmtree(self.out, ignore_errors=True)
        os.environ.pop('FAL_KEY', None)

    def tearDown(self):
        providers.http = self.real_http
        os.environ.pop('FAL_KEY', None)


class BackgroundDetection(Base):
    def test_real_fal_layers_background_is_last(self):
        arrs = [split.load_rgba(f) for f in LAYERS]
        bg, fg, notes = split.order_model_layers(arrs)
        self.assertEqual(bg, 3, 'fal returned the background last for this picture')
        self.assertEqual(fg, [0, 1, 2])
        self.assertIn('last', notes[-1])

    def test_background_first_also_found(self):
        arrs = [split.load_rgba(f) for f in LAYERS]
        arrs = [arrs[3]] + arrs[:3]
        bg, fg, _ = split.order_model_layers(arrs)
        self.assertEqual((bg, fg), (0, [1, 2, 3]))

    def test_no_opaque_layer_warns(self):
        a = np.zeros((10, 10, 4), np.uint8)
        b = a.copy(); b[:5, :, 3] = 255
        bg, _, notes = split.order_model_layers([a, b])
        self.assertEqual(bg, 1)
        self.assertTrue(any('no layer is fully opaque' in n for n in notes))


class FalRequestShapes(Base):
    def test_split_body_matches_the_proven_shape(self):
        req = providers.get('fal').request('split', {'images': [('image/jpeg', 'AAAA')], 'size': '1K', 'aspect': '2:3',
                                                     'names': ['sofa', 'table']})
        self.assertEqual(req['url'], 'https://queue.fal.run/google/nano-banana-3/layer-decomposition')
        b = req['body']
        self.assertEqual(set(b), {'image_url', 'layers', 'prompt', 'aspect_ratio', 'resolution', 'thinking_level',
                                  'sync_mode'})
        self.assertTrue(b['layers'][0].startswith('Layer 0:'))
        self.assertEqual((b['resolution'], b['thinking_level'], b['sync_mode']), ('1K', 'high', True))
        self.assertNotIn(FAKE_KEY, json.dumps(req))
        self.assertIn('redacted', req['headers']['Authorization'])

    def test_every_feature_builds_or_says_why_not(self):
        p = {'prompt': 'x', 'images': [('image/png', 'AAAA')] * 3, 'size': '2K', 'aspect': '1:1'}
        for name in ('fal', 'gemini'):
            ad = providers.get(name)
            for f in providers.FEATURES:
                req = ad.request(f, dict(p, images=p['images'][:1] if f in ('edit', 'split', 'depth', 'normals') else p['images']))
                self.assertTrue(req['url'].startswith('https://'))
                lo, hi, note = ad.estimate(f, p)
                self.assertTrue(note)

    def test_unsupported_is_a_plain_message(self):
        with self.assertRaises(providers.Unsupported) as c:
            providers.get('fal').request('upscale', {'images': [('image/png', 'AAAA')], 'size': '1K'})
        self.assertIn('2K, 4K or 8K', str(c.exception))
        with self.assertRaises(providers.Unsupported) as c:
            providers.get('custom').request('split', {'images': []})
        self.assertIn('not set up', str(c.exception))
        with self.assertRaises(providers.Unsupported):
            providers.get('nope')


class FalMockedCall(Base):
    def test_send_parses_layers_and_cost(self):
        fake = FakeFal({'layers': [image_file(f) for f in LAYERS], 'description': ''})
        providers.http = fake
        ad = providers.get('fal')
        req = ad.request('split', {'images': [('image/jpeg', 'AAAA')], 'size': '1K', 'aspect': '2:3', 'n_layers': 4})
        res = ad.send(req, FAKE_KEY, poll=0)
        self.assertEqual(len(res['images']), 4)
        self.assertAlmostEqual(res['cost_usd'], 0.205878746)
        self.assertEqual(fake.calls[0][2]['Authorization'], 'Key ' + FAKE_KEY)

    def test_full_split_with_mocked_fal(self):
        os.environ['FAL_KEY'] = FAKE_KEY
        fake = FakeFal({'layers': [image_file(f) for f in LAYERS], 'description': ''})
        providers.http = fake
        code, text = run_main([os.path.join(ROOM, 'photo.jpg'), '-o', self.out, '--mode', 'decompose',
                               '--names', 'sofa,coffee table,potted palm', '--yes'])
        self.assertEqual(code, 0, text)
        self.assertNotIn(FAKE_KEY, text)
        J = json.load(open(os.path.join(self.out, 'layers.json')))
        self.assertEqual([l['name'] for l in J['layers']], ['background', 'sofa', 'coffee table', 'potted palm'])
        self.assertEqual(J['layers'][0]['coverage'], 1.0)
        self.assertLess(J['recompose']['mean_diff'], 3)
        log = open(os.path.join(self.out, 'cost_log.csv')).read()
        self.assertIn('0.20588', log)
        self.assertNotIn(FAKE_KEY, log)
        for f in glob.glob(os.path.join(self.out, '**', '*'), recursive=True):
            if os.path.isfile(f) and not f.endswith('.png'):
                self.assertNotIn(FAKE_KEY, open(f, errors='ignore').read(), f)

    def test_depth_split_with_mocked_fal(self):
        os.environ['FAL_KEY'] = FAKE_KEY
        # a rainbow depth map: red (near) at the bottom, blue (far) at the top, like Google's scale
        H, W = 1248, 832
        hue = np.linspace(240, 0, H)[:, None].repeat(W, 1)
        hsv = np.dstack([hue / 2, np.full((H, W), 255), np.full((H, W), 255)]).astype(np.uint8)
        import cv2
        rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
        p = os.path.join(WORK, 'fake_depth.png')
        Image.fromarray(rgb).save(p)
        providers.http = FakeFal({'image': image_file(p), 'task': 'metric_depth', 'description': ''}, units='0.131483564')
        near, (lo, hi) = split.decode_depth(rgb)
        self.assertGreater(near[-10:].mean(), near[:10].mean())            # bottom (red) is nearer
        self.assertTrue(0.7 < lo < hi < 9)
        if split.vision_mac.HAVE_VISION:
            code, text = run_main([os.path.join(ROOM, 'photo.jpg'), '-o', self.out, '--mode', 'local',
                                   '--depth-split', '--depth-source', 'api', '--yes'])
            if 'Vision found no person or clear subject' not in text:
                self.assertEqual(code, 0, text)
                self.assertTrue(os.path.exists(os.path.join(self.out, 'depth.png')))


class CostGate(Base):
    def test_no_yes_means_nothing_is_sent(self):
        os.environ['FAL_KEY'] = FAKE_KEY
        code, text = run_main([os.path.join(ROOM, 'photo.jpg'), '-o', self.out, '--mode', 'decompose'])
        self.assertEqual(code, 2)
        self.assertIn('Nothing was sent', text)
        self.assertIn('₹', text)

    def test_dry_run_prints_request_and_redacts_key(self):
        os.environ['FAL_KEY'] = FAKE_KEY
        code, text = run_main([os.path.join(ROOM, 'photo.jpg'), '-o', self.out, '--mode', 'decompose', '--dry-run'])
        self.assertEqual(code, 0)
        self.assertIn('POST https://queue.fal.run/google/nano-banana-3/layer-decomposition', text)
        self.assertIn('redacted', text)
        self.assertNotIn(FAKE_KEY, text)
        self.assertFalse(os.path.exists(self.out), 'a dry run writes nothing')

    def test_gemini_dry_run_is_marked_untested(self):
        code, text = run_main([os.path.join(ROOM, 'photo.jpg'), '-o', self.out, '--mode', 'decompose',
                               '--provider', 'gemini', '--dry-run'])
        self.assertEqual(code, 0)
        self.assertIn('untested live', text)
        self.assertIn('generativelanguage.googleapis.com', text)

    def test_missing_key_is_a_plain_message(self):
        code, text = run_main([os.path.join(ROOM, 'photo.jpg'), '-o', self.out, '--mode', 'decompose',
                               '--provider', 'fal', '--yes'])
        self.assertEqual(code, 4)
        self.assertIn('no key for fal', text)


class Config(Base):
    def test_config_never_holds_a_key(self):
        p = providers.save_config({'provider': 'fal', 'key_env': 'FAL_KEY', 'key_file': '/somewhere/private.env'})
        self.assertEqual(json.load(open(p)), {'provider': 'fal', 'key_env': 'FAL_KEY', 'key_file': '/somewhere/private.env'})
        with self.assertRaises(ValueError):
            providers.save_config({'provider': 'fal', 'key': FAKE_KEY})
        os.remove(p)

    def test_key_file_is_read(self):
        kf = os.path.join(WORK, 'private.env')
        open(kf, 'w').write('FAL_KEY=%s\n' % FAKE_KEY)
        self.assertEqual(providers.read_key('FAL_KEY', kf), FAKE_KEY)
        os.remove(kf)


@unittest.skipUnless(os.path.exists(os.path.join(SKILL, 'node_modules', 'puppeteer-core')), 'run scripts/setup.sh first')
class SvgFile(Base):
    def test_layered_svg_becomes_layers(self):
        code, text = run_main(['-o', self.out, '--svg-file', os.path.join(SKILL, 'tests', 'fixtures', 'poster.svg')])
        self.assertEqual(code, 0, text)
        J = json.load(open(os.path.join(self.out, 'layers.json')))
        self.assertGreaterEqual(len(J['layers']), 3)
        self.assertTrue(any(l['role'] == 'text' for l in J['layers']))


if __name__ == '__main__':
    unittest.main()
