#!/usr/bin/env python3
"""nano-banana-3: provider set-up and the single-call features (everything except split, which is split.py).

  nb3 provider list                          which provider exposes which feature (and what is proven)
  nb3 provider show                          the saved provider and where its key is (never the key)
  nb3 provider set fal|gemini|custom [--key-env NAME] [--key-file PATH] [--custom-file PATH]

  nb3 generate --prompt "..." -o out.png [--size 1K] [--aspect 2:3] [--transparent]
  nb3 edit picture.png --prompt "..." -o out.png [--swatch swatch.png]
  nb3 multiref a.png b.png ... --prompt "..." -o out.png        (2 to 14 reference pictures)
  nb3 depth picture.png -o depth.png        nb3 normals picture.png -o normals.png
  nb3 svg --prompt "..." -o poster.svg [picture.png]
  nb3 upscale picture.png --size 2K|4K|8K -o big.png

Every paid call prints the provider, endpoint, size and expected cost first and needs --yes (or a typed y
in a terminal). --dry-run prints the exact request with the key redacted and stops. Options for all
features: --provider auto|fal|gemini|custom, --yes, --dry-run, --ledger cost_log.csv, --timeout S.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import providers  # noqa: E402

FEATURE_CMDS = ['generate', 'edit', 'multiref', 'depth', 'normals', 'svg', 'upscale']


def die(msg, code=1):
    print('ERROR: ' + msg, file=sys.stderr, flush=True)
    sys.exit(code)


def cmd_provider(argv):
    ap = argparse.ArgumentParser(prog='nb3 provider')
    ap.add_argument('action', choices=['list', 'show', 'set'])
    ap.add_argument('name', nargs='?')
    ap.add_argument('--key-env', help='environment variable / key-file line name that holds the key')
    ap.add_argument('--key-file', help='private file outside this folder with a NAME=key line')
    ap.add_argument('--custom-file', help='custom provider: path of your custom.json')
    a = ap.parse_args(argv)
    if a.action == 'list':
        print(providers.status_table())
        return
    if a.action == 'show':
        cfg = providers.load_config()
        if not cfg.get('provider'):
            print('no provider saved yet (%s). Run: nb3 provider set fal|gemini|custom' % providers.config_path())
            for n in ('fal', 'gemini'):
                ad = providers.get(n)
                print('  %s key (%s): %s' % (n, ad.key_env, 'found' if providers.read_key(ad.key_env) else 'not found'))
            return
        try:
            ad = providers.get(cfg['provider'])
        except providers.Unsupported as e:
            die(str(e), 4)
        env = cfg.get('key_env') or ad.key_env
        print('provider : %s   (saved in %s)' % (ad.name, providers.config_path()))
        print('key name : %s' % env)
        print('key file : %s' % (cfg.get('key_file') or '(environment variable, or the default private files)'))
        print('key      : %s' % ('found (not shown)' if providers.read_key(env, cfg.get('key_file')) else 'NOT FOUND'))
        return
    if a.name not in providers.adapters():
        die('provider must be one of: %s' % ', '.join(providers.adapters()))
    cfg = {'provider': a.name}
    if a.key_env:
        cfg['key_env'] = a.key_env
    if a.key_file:
        kf = os.path.abspath(os.path.expanduser(a.key_file))
        skill = os.path.dirname(HERE)
        if kf.startswith(skill + os.sep):
            die('keep the key file OUTSIDE the skill folder (it could be committed by mistake)')
        cfg['key_file'] = kf
    if a.custom_file:
        cfg['custom_file'] = os.path.abspath(os.path.expanduser(a.custom_file))
    p = providers.save_config(cfg)
    ad = providers.get(a.name)
    env = cfg.get('key_env') or ad.key_env
    print('saved: provider %s in %s (the key itself is not stored there)' % (a.name, p))
    print('key %s: %s' % (env, 'found (not shown)' if providers.read_key(env, cfg.get('key_file')) else
                          'NOT FOUND yet: put %s=<your key> in a private file and pass --key-file, or export it' % env))


def cmd_feature(feature, argv):
    ap = argparse.ArgumentParser(prog='nb3 ' + feature)
    ap.add_argument('pictures', nargs='*')
    ap.add_argument('-o', '--out', required=True)
    ap.add_argument('--prompt')
    ap.add_argument('--size', default='1K', choices=providers.SIZES)
    ap.add_argument('--aspect', help='e.g. 2:3, 9:16, 1:1 (default: from the input picture, else 1:1)')
    ap.add_argument('--thinking', choices=['minimal', 'medium', 'high'])
    ap.add_argument('--transparent', action='store_true', help='generate/edit: transparent background (PNG alpha)')
    ap.add_argument('--swatch', help='edit: a flat colour swatch picture sent as a second reference')
    ap.add_argument('--provider', default='auto', choices=['auto'] + list(providers.adapters()))
    ap.add_argument('--yes', '--confirm-cost', dest='yes', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--ledger')
    ap.add_argument('--timeout', type=int, default=900)
    a = ap.parse_args(argv)
    if feature in ('generate', 'edit', 'multiref', 'svg') and not a.prompt:
        die('%s needs --prompt "..."' % feature)
    need = {'generate': (0, 0), 'edit': (1, 1), 'multiref': (2, 14), 'depth': (1, 1), 'normals': (1, 1),
            'svg': (0, 14), 'upscale': (1, 14)}[feature]
    if not need[0] <= len(a.pictures) <= need[1]:
        die('%s takes %s input picture(s); got %d' % (feature, '%d to %d' % need if need[0] != need[1] else need[0],
                                                      len(a.pictures)))
    for f in a.pictures + ([a.swatch] if a.swatch else []):
        if not os.path.isfile(f):
            die('picture not found: ' + f)
    imgs, aspect = [], a.aspect
    for f in a.pictures + ([a.swatch] if a.swatch else []):
        keep_png = f.lower().endswith('.png') and feature in ('edit', 'multiref', 'upscale')
        mime, b64, (W, H) = providers.to_input(f, None if feature == 'upscale' else 1536, 'PNG' if keep_png else 'JPEG')
        imgs.append((mime, b64))
        if aspect is None and f == (a.pictures or [None])[0] and feature != 'upscale':
            aspect = providers.nearest_aspect(W, H)
    p = {'prompt': a.prompt, 'images': imgs, 'size': a.size, 'aspect': aspect, 'thinking': a.thinking,
         'transparent': a.transparent}
    try:
        ad, why = providers.choose(a.provider, dry_run=a.dry_run)
        if ad is None:
            die('no provider set up and no key found: run "nb3 provider set fal|gemini|custom" (see README).', 3)
        print('provider: %s (%s)' % (ad.name, why))
        res = providers.run(ad, feature, p, a, a.ledger or os.path.join(os.path.dirname(os.path.abspath(a.out)),
                                                                        'cost_log.csv'))
    except providers.Unsupported as e:
        die(str(e), 4)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or '.', exist_ok=True)
    root, ext = os.path.splitext(a.out)
    written = []
    if res['svg'] is not None:
        open(a.out if ext == '.svg' else root + '.svg', 'wb').write(res['svg'])
        written.append(a.out if ext == '.svg' else root + '.svg')
        if res['preview']:
            open(root + '_preview.png', 'wb').write(res['preview'])
            written.append(root + '_preview.png')
    for i, d in enumerate(res['images']):
        f = a.out if i == 0 else '%s_%d%s' % (root, i, ext or '.png')
        open(f, 'wb').write(d)
        written.append(f)
    if not written:
        die('the provider answered but sent no file. Text: %s' % res['text'][:300])
    print('wrote ' + ', '.join(written))


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'):
        print(__doc__)
        return
    cmd, rest = sys.argv[1], sys.argv[2:]
    if cmd == 'provider':
        cmd_provider(rest)
    elif cmd in FEATURE_CMDS:
        cmd_feature(cmd, rest)
    else:
        die('unknown command %s. Commands: provider, %s (and split/animate/proof/review/run via scripts/nb3)'
            % (cmd, ', '.join(FEATURE_CMDS)))


if __name__ == '__main__':
    main()
