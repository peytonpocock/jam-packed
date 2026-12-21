# engine.py
# Runtime logic for the playground: presets, keyboard shortcuts, calibration, fader box.
# The build script loads this file into a Text DAT called "engine" inside the
# "jam" network. Edit it here; press R in the build Text DAT or re-run the
# build to pick up changes.

import json
import os
import random
import sys

# Filled in by build_playground.py
JAM = '/project1/jam'
PRESETS = ''
LIBDIR = ''
VIDEOS = ''

LOOK_PARS = ['Intensity', 'Hue', 'Huespeed', 'Trail', 'Warp', 'Glow', 'Shape', 'Zoom', 'Spin']
VIDEO_PARS = ['Videomix', 'Lookmix', 'React', 'Videohue', 'Videosat']
FX_PARS = ['Bloom', 'Rgbsplit', 'Scanlines', 'Pixelate', 'Posterize', 'Pulse', 'Invert',
           'Huerotate', 'Vignette', 'Grain', 'Kaleido']
MENU_PARS = ['Look', 'Videoblend', 'Mirror']
_state = {'master': 1.0, 'blackout': False}


def J(name=''):
    return op(JAM + ('/' + name if name else ''))


def C():
    return J('controls')


def say(msg):
    print('[jam] ' + msg)
    try:
        ui.status = msg
    except Exception:
        pass


# ---------- presets ----------

def load_presets():
    try:
        with open(PRESETS) as f:
            return json.load(f)
    except Exception as e:
        say('Could not read presets: {}'.format(e))
        return {}


def apply_preset(slot):
    p = load_presets().get(str(slot))
    if not p:
        say('Preset {} is empty. Set Slot to {} and press Save preset to fill it.'.format(slot, slot))
        return
    c = C()
    for name in MENU_PARS:
        if name in p:
            getattr(c.par, name).menuIndex = int(p[name])
    for name in LOOK_PARS + VIDEO_PARS + FX_PARS:
        if name in p:
            getattr(c.par, name).val = p[name]
    for name in FX_PARS + ['Mirror']:                   # effects a preset doesn't mention switch off
        if name not in p:
            par = getattr(c.par, name)
            par.val = par.default
    c.par.Slot = int(slot)
    fader_forget()
    say('Preset {}: {}'.format(slot, p.get('name', '')))


def save_preset():
    c = C()
    slot = str(int(c.par.Slot))
    data = load_presets()
    old = data.get(slot, {})
    p = {'name': old.get('name', 'Preset ' + slot)}
    for name in MENU_PARS:
        p[name] = getattr(c.par, name).menuIndex
    for name in LOOK_PARS + VIDEO_PARS + FX_PARS:
        p[name] = round(float(getattr(c.par, name).eval()), 3)
    data[slot] = p
    with open(PRESETS, 'w') as f:
        json.dump(data, f, indent=2)
    say('Saved preset {} ({}). Rename it in presets/looks.json if you like.'.format(slot, p['name']))


def randomize():
    c = C()
    c.par.Look.menuIndex = random.randint(0, len(c.par.Look.menuNames) - 1)
    c.par.Intensity = random.uniform(0.4, 0.9)
    c.par.Hue = random.random()
    c.par.Huespeed = random.uniform(0.0, 0.6)
    c.par.Trail = random.uniform(0.5, 0.95)
    c.par.Warp = random.uniform(0.1, 0.9)
    c.par.Glow = random.uniform(0.2, 0.7)
    c.par.Shape = random.random()
    c.par.Zoom = random.uniform(-0.3, 0.8)
    c.par.Spin = random.uniform(-0.5, 0.5)
    fader_forget()
    say('Randomized')


# ---------- calibration ----------

def calibrate():
    """Step out of view after pressing: captures the empty room in 3 seconds."""
    say('Capturing the empty room in 3 seconds. Step out of view!')
    run("op('{}').module.capture_background()".format(J('engine').path), delayMilliSeconds=3000)


def capture_background():
    c = C()
    if c.par.Source.menuIndex == 0:
        try:
            import numpy
            arr = J('src_kinect').numpyArray()[:, :, 0]
            valid = arr[arr > 0]
            if valid.size > 500:
                lo, hi = numpy.percentile(valid, [1, 99])
                c.par.Near.normMax = float(hi) * 1.5
                c.par.Far.normMax = float(hi) * 1.5
                c.par.Near = float(lo) * 0.5
                c.par.Far = float(hi) * 1.02
            else:
                say('The Kinect image looks empty. Check src_kinect for errors.')
        except Exception as e:
            say('Depth range check skipped: {}'.format(e))
    bg = J('bg')
    bg.par.active = True
    run("op('{}').par.active = False".format(bg.path), delayFrames=4)
    c.par.Usebg = True
    say('Background captured. Only people should light up now (D shows the mask).')


def clear_background():
    C().par.Usebg = False
    say('Background cleared')


# ---------- show controls ----------

def toggle_blackout():
    c = C()
    if _state['blackout']:
        c.par.Master = _state['master']
        _state['blackout'] = False
        say('Blackout off')
    else:
        _state['master'] = c.par.Master.eval() or 1.0
        c.par.Master = 0.0
        _state['blackout'] = True
        say('Blackout on')


def toggle_debug():
    c = C()
    c.par.Debug = not c.par.Debug.eval()


def toggle_fullscreen():
    w = J('window1')
    is_open = getattr(w, 'isOpen', False)
    if is_open:
        w.par.winclose.pulse()
    else:
        w.par.winopen.pulse()


def next_look():
    c = C()
    c.par.Look.menuIndex = (c.par.Look.menuIndex + 1) % len(c.par.Look.menuNames)
    say('Look: ' + c.par.Look.menuLabels[c.par.Look.menuIndex])


def next_blend():
    c = C()
    c.par.Videoblend.menuIndex = (c.par.Videoblend.menuIndex + 1) % len(c.par.Videoblend.menuNames)
    say('Blend: ' + c.par.Videoblend.menuLabels[c.par.Videoblend.menuIndex])


# ---------- video library ----------

_vid = {'started': False, 'deck': 0, 'fading': False, 'to': 0, 'fade_start': 0.0,
        'clip_start': 0.0, 'current': None, 'cat': [], 'mtime': None, 'warned': False}


def _catalog():
    path = LIBDIR + '/catalog.yaml'
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        _vid['cat'] = []
        return []
    if mtime != _vid['mtime']:
        if LIBDIR not in sys.path:
            sys.path.insert(0, LIBDIR)
        import catalog_io
        try:
            _vid['cat'] = catalog_io.load(path)
            _vid['mtime'] = mtime
        except Exception as e:
            say('Could not read catalog.yaml: {}'.format(e))
    return _vid['cat']


def _as_list(v):
    if isinstance(v, list):
        return [str(x).lower() for x in v]
    return [str(v).lower()] if v not in (None, '') else []


def candidates():
    c = C()
    lo, hi = int(c.par.Energymin), int(c.par.Energymax)
    orient = c.par.Orientation.eval()
    use = c.par.Usefor.eval()
    want = [t.strip().lower() for t in c.par.Tags.eval().split(',') if t.strip()]
    out = []
    for e in _catalog():
        if e.get('enabled') is False or not e.get('file'):
            continue
        if not os.path.exists(os.path.join(VIDEOS, e['file'])):
            continue
        energy = e.get('energy')
        if isinstance(energy, (int, float)) and not (lo <= energy <= hi):
            continue
        if orient != 'any' and e.get('orientation') not in (orient, 'square'):
            continue
        if use != 'any' and use not in _as_list(e.get('use')):
            continue
        if want:
            words = _as_list(e.get('tags')) + _as_list(e.get('colors')) + [str(e.get('id', '')).lower(),
                                                                         str(e.get('pace', '')).lower()]
            if not any(w in words for w in want):
                continue
        out.append(e)
    return out


def library_summary():
    cat = _catalog()
    ok = candidates()
    if not cat:
        return 'Video library: no catalog yet. Put clips in Videos/originals and ask Claude to scan them.'
    return 'Video library: {} clips in the catalog, {} match the current Video filters.'.format(len(cat), len(ok))


def _load(deck_index, entry):
    deck = J(('vid_a', 'vid_b')[deck_index])
    deck.par.file = os.path.join(VIDEOS, entry['file']).replace('\\', '/')
    deck.par.play = True
    for name in ('cuepulse',):
        p = getattr(deck.par, name, None)
        if p is not None:
            try:
                p.pulse()
            except Exception:
                pass


def next_clip(fade=True):
    pool = candidates()
    if not pool:
        if not _vid['warned']:
            say(library_summary())
            _vid['warned'] = True
        _vid['clip_start'] = absTime.seconds
        return
    _vid['warned'] = False
    choices = [e for e in pool if e is not _vid['current'] and e.get('id') != (_vid['current'] or {}).get('id')]
    entry = random.choice(choices or pool)
    c = C()
    now = absTime.seconds
    if not _vid['started'] or not fade or c.par.Fadetime.eval() <= 0.01:
        _load(_vid['deck'], entry)
        c.par.Videoxfade = float(_vid['deck'])
        _vid['clip_start'] = now
    else:
        target = 1 - _vid['deck']
        _load(target, entry)
        _vid.update(fading=True, to=target, fade_start=now)
    _vid['current'] = entry
    _vid['started'] = True
    c.par.Nowplaying = '{}  (energy {}, {})'.format(entry.get('id'), entry.get('energy', '?'),
                                                  ', '.join(_as_list(entry.get('tags'))[:4]) or 'no tags')



# ---------- audio analysis and beat detection ----------
# TouchDesigner's audio CHOPs (built by build_playground.py) split the input from the
# Audio page into bass / mids / highs and give an RMS level for each every frame.
# Here those levels become meters, kick or snare hits, and a BPM estimate.
# Autobeat on the FX page picks how the Beat pulse uses it.

_beat = {'prev': 0.0, 'flux_mean': 0.0, 'flux_var': 0.0, 'peak': 1e-6,
         'band_peak': {'low': 1e-6, 'mid': 1e-6, 'high': 1e-6},
         'last_hit': -10.0, 'hits': [], 'bpm': None, 'anchor': 0.0, 'phase': 1.0}


def _chop_level(name):
    o = J(name)
    if o is None or o.numChans == 0:
        return None
    return float(abs(o[0][0]))


def _fft_levels():
    """Fallback if the audio CHOPs are missing: band levels straight from audio_in with numpy."""
    a = J('audio_in')
    if a is None or a.numChans == 0 or a.numSamples < 64:
        return None
    import numpy as np
    x = a.numpyArray()
    x = (x.mean(axis=0) if x.ndim > 1 else x) * C().par.Audiogain.eval()
    rate = max(a.rate, 1.0)
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)))) / len(x)
    f = np.fft.rfftfreq(len(x), 1.0 / rate)
    lo, hi = C().par.Lowcut.eval(), C().par.Highcut.eval()

    def bandsum(m):
        return float(np.sqrt(np.sum(spec[m] ** 2)))
    return {'low': bandsum((f >= 30) & (f < lo)), 'mid': bandsum((f >= lo) & (f < hi * 0.5)),
            'high': bandsum(f >= hi), 'all': float(np.sqrt(np.mean(x * x)))}


def audio_levels():
    """Raw band levels this frame: {'low', 'mid', 'high', 'all'}, or None with no audio."""
    got = {k: _chop_level('lvl_' + k) for k in ('low', 'mid', 'high', 'all')}
    if any(v is None for v in got.values()):
        return _fft_levels()
    return got


def _tempo(hits):
    """Median gap between recent hits, folded into 80 to 170 BPM."""
    gaps = [b - a for a, b in zip(hits, hits[1:]) if 0.2 < b - a < 2.0]
    if len(gaps) < 4:
        return None
    bpms = []
    for g in gaps:
        bpm = 60.0 / g
        while bpm < 80:
            bpm *= 2
        while bpm > 170:
            bpm /= 2
        bpms.append(bpm)
    bpms.sort()
    mid = bpms[len(bpms) // 2]
    near = [b for b in bpms if abs(b - mid) < mid * 0.05]   # average around the median, frames are coarse
    return sum(near) / len(near)


def beat_frame(c, now):
    lv = audio_levels() if c.par.Audioon.eval() else None
    if lv is None:
        return
    b = _beat
    gate = c.par.Noisegate.eval()
    c.par.Inputlevel = min(1.0, lv['all'] * 2.0)
    quiet = lv['all'] < gate
    # meters: each band against its own loudest recent level (slow automatic gain)
    for k, par in (('low', 'Bass'), ('mid', 'Mid'), ('high', 'High')):
        v = 0.0 if quiet else lv[k]
        b['band_peak'][k] = max(v, b['band_peak'][k] * 0.997, gate * 0.5, 1e-6)
        getattr(c.par, par).val = min(1.0, v / b['band_peak'][k])
    which = c.par.Beatband.eval()
    if which == 'both':
        sig = c.par.Bass.eval() + c.par.Mid.eval()
    else:
        sig = c.par.Bass.eval() if which == 'low' else c.par.Mid.eval()
    c.par.Audiolevel = min(1.0, sig)

    mode = c.par.Autobeat.eval()
    if mode == 'off':
        return
    # onset: a jump in the chosen band well above its usual frame-to-frame jumps
    flux = max(0.0, sig - b['prev'])
    b['prev'] = sig
    k = 0.03
    b['flux_mean'] += k * (flux - b['flux_mean'])
    b['flux_var'] += k * ((flux - b['flux_mean']) ** 2 - b['flux_var'])
    sens = c.par.Beatsens.eval()
    thresh = b['flux_mean'] + (3.2 - 2.4 * sens) * (b['flux_var'] ** 0.5)
    hit = (not quiet) and flux > thresh and sig > 0.3 and now - b['last_hit'] > 0.22

    if hit:
        b['last_hit'] = now
        b['hits'] = [t for t in b['hits'] if now - t < 8.0] + [now]
        bpm = _tempo(b['hits'])
        if bpm:
            b['bpm'] = bpm if b['bpm'] is None else b['bpm'] + 0.25 * (bpm - b['bpm'])
            c.par.Bpm = round(b['bpm'], 1)

    if mode == 'hits':
        # each kick fires one pulse that fades over half a beat
        period = 60.0 / (b['bpm'] or c.par.Bpm.eval())
        b['phase'] = min(1.0, (now - b['last_hit']) / max(period, 0.2))
    else:
        # tempo: steady clock at the detected BPM, pulled into line by each kick
        period = 60.0 / max(c.par.Bpm.eval(), 1.0)
        if hit:
            ph = ((now - b['anchor']) / period) % 1.0
            if ph < 0.3 or ph > 0.7:
                b['anchor'] = now                      # close to a beat: snap to it
        b['phase'] = ((now - b['anchor']) / period) % 1.0
    c.par.Beatphase = b['phase']


def next_autobeat():
    c = C()
    p = c.par.Autobeat
    names = list(p.menuNames)
    p.val = names[(names.index(p.eval()) + 1) % len(names)]
    say('Auto beat: ' + p.menuLabels[p.menuIndex])



# ---------- drop ----------
# Press G (or the Drop button) when the drop lands: everything goes wild for a
# few bars in time with the BPM, then eases back to exactly how it was.
# The Drop page sets how long, how wild, which style and what else changes.

DROP_STYLES = {
    # par: value at full drop. A function gets the beat count and returns a value.
    # Bloom is never touched by a drop.
    'chaos': {'Pulse': 1.0, 'Rgbsplit': 0.6, 'Warp': 0.9, 'Glow': 0.8, 'Zoom': 0.6,
              'Spin': 0.5, 'Huespeed': 0.8, 'Intensity': 1.0, 'Kaleido': 6, 'Grain': 0.3,
              'Huerotate': lambda beat: (beat * 0.125) % 1.0},
    'glitch': {'Pulse': 1.0, 'Rgbsplit': 0.9, 'Pixelate': 0.5, 'Scanlines': 0.7, 'Posterize': 0.5,
               'Grain': 0.5, 'Warp': 0.6},
    'kaleido': {'Pulse': 0.8, 'Kaleido': 8, 'Mirror': 3, 'Spin': 0.8, 'Zoom': 0.7,
                'Glow': 0.6, 'Huespeed': 0.5},
    'colour': {'Pulse': 1.0, 'Glow': 0.9, 'Huespeed': 1.0, 'Videosat': 2.0,
               'Intensity': 1.0, 'Huerotate': lambda beat: (beat * 0.25) % 1.0,
               'Videohue': lambda beat: (beat * 0.0625) % 1.0},
    'warp': {'Pulse': 0.8, 'Warp': 1.0, 'React': 1.0, 'Zoom': -0.6, 'Spin': -0.5, 'Rgbsplit': 0.3,
             'Videoblend': 3},
    # tunnel: rush forwards with long trails
    'tunnel': {'Pulse': 0.8, 'Zoom': 1.0, 'Spin': 0.6, 'Trail': 0.95, 'Kaleido': 4, 'Vignette': 0.7,
               'Huespeed': 0.4},
    # retro: 8-bit arcade crunch
    'retro': {'Pulse': 0.9, 'Pixelate': 0.8, 'Posterize': 0.8, 'Scanlines': 0.6, 'Rgbsplit': 0.3,
              'Grain': 0.2, 'Videosat': 1.6},
    # mirror: quad mirror whose spin flips direction every bar
    'mirror': {'Pulse': 0.9, 'Mirror': 3, 'Zoom': 0.4, 'Intensity': 0.9,
               'Spin': lambda beat: 0.6 if int(beat // 4) % 2 == 0 else -0.6,
               'Huerotate': lambda beat: (beat * 0.125) % 1.0},
    # liquid: everything melts and paints over itself
    'liquid': {'Pulse': 0.6, 'Warp': 1.0, 'Trail': 0.97, 'Shape': 0.8, 'React': 0.8, 'Huespeed': 0.6,
               'Videoblend': 4},
    # spotlight: the video takes over, dark edges and hard kicks
    'spotlight': {'Pulse': 1.0, 'Videomix': 1.0, 'Lookmix': 0.3, 'Vignette': 0.9, 'Rgbsplit': 0.25,
                  'Videosat': 1.4},
}
_drop = {'on': False, 'start': 0.0, 'saved': {}, 'beat': -1}


def _beat_len():
    return 60.0 / max(C().par.Bpm.eval(), 1.0)


def trigger_drop():
    """Start a drop, or end the current one early (it still eases back)."""
    c = C()
    now = absTime.seconds
    if _drop['on']:
        bars = c.par.Dropbars.eval()
        held = (now - _drop['start']) / (_beat_len() * 4)
        if held < bars:                                  # jump to the ease-back
            _drop['start'] = now - bars * 4 * _beat_len()
        return
    style = DROP_STYLES.get(c.par.Dropstyle.eval(), DROP_STYLES['chaos'])
    names = set(style) | {'Look', 'Videoblend'}
    _drop.update(on=True, start=now, beat=-1,
                 saved={n: getattr(c.par, n).eval() for n in names if getattr(c.par, n, None) is not None})
    say('DROP! {} for {} bars'.format(c.par.Dropstyle.eval(), c.par.Dropbars.eval()))


def _set(par, value):
    if par.isMenu:
        par.menuIndex = int(round(value)) % len(par.menuNames)
    elif par.isInt:
        par.val = int(round(value))
    elif par.isToggle:
        par.val = bool(value >= 0.5)
    else:
        par.val = value


def drop_frame(c, now):
    if not _drop['on']:
        return
    beat_len = _beat_len()
    beats = (now - _drop['start']) / beat_len
    hold = c.par.Dropbars.eval() * 4
    ease = c.par.Dropreturn.eval() * 4
    amount = c.par.Dropamount.eval()
    if beats < hold:
        e = 1.0
    elif beats < hold + ease and ease > 0:
        x = (beats - hold) / ease
        e = 1.0 - x * x * (3 - 2 * x)                    # smooth ease back
    else:
        e = 0.0

    if e <= 0.0:
        for n, v in _drop['saved'].items():               # back to exactly how it was
            p = getattr(c.par, n, None)
            if p is not None:
                try:
                    p.val = v
                except Exception:
                    pass
        _drop['on'] = False
        c.par.Dropstate = ''
        say('Drop finished')
        return

    style = DROP_STYLES.get(c.par.Dropstyle.eval(), DROP_STYLES['chaos'])
    for n, target in style.items():
        p = getattr(c.par, n, None)
        if p is None or n not in _drop['saved']:
            continue
        base = _drop['saved'][n]
        if p.isMenu:
            base = p.menuNames.index(base) if base in p.menuNames else 0
        tv = target(beats) if callable(target) else target
        if p.isMenu or p.isInt or p.isToggle:
            _set(p, tv if e * amount > 0.5 else base)
        else:
            _set(p, float(base) + (tv - float(base)) * e * amount)

    # things that happen on the beat while the drop is held
    whole = int(beats)
    if beats < hold and whole != _drop['beat']:
        _drop['beat'] = whole
        every = {'off': 0, 'bar': 4, 'half': 2, 'beat': 1}.get(c.par.Dropcuts.eval(), 0)
        if every and whole > 0 and whole % every == 0:
            next_clip(fade=False)
        if c.par.Droplooks.eval() and whole > 0 and whole % 4 == 0:
            next_look()
    if beats < hold:
        c.par.Dropstate = 'DROP  bar {} of {}'.format(int(beats // 4) + 1, int(hold // 4))
    else:
        c.par.Dropstate = 'easing back'
    if beats >= hold and 'Look' in _drop['saved'] and c.par.Droplooks.eval():
        c.par.Look = _drop['saved']['Look']             # land back on your look as it eases out



# ---------- fader box (public MIDI faders) ----------
# Each fader drives one "target" picked on the Faders page. A fader only takes
# over once someone moves it. When nobody touches the box for a while,
# everything it changed glides back to how you had it.

FADER_COUNT = 6
FADER_DEFAULTS = ['look', 'hue', 'huespeed', 'motion', 'trippy', 'glitch']
# key, menu label, [(parameter, low, high)]; low/high None means a menu picked along the fader
FADER_TARGETS = [
    ('none', 'Nothing', []),
    ('look', 'Look (all 8 along the fader)', [('Look', None, None)]),
    ('hue', 'Colour', [('Hue', 0.0, 1.0)]),
    ('huespeed', 'Colour cycling speed', [('Huespeed', 0.0, 0.9)]),
    ('motion', 'Speed: zoom and spin', [('Zoom', 0.0, 0.9), ('Spin', 0.0, 0.7)]),
    ('zoom', 'Zoom (in to out)', [('Zoom', -1.0, 1.4)]),
    ('spin', 'Spin (left to right)', [('Spin', -0.7, 0.7)]),
    ('intensity', 'Intensity', [('Intensity', 0.2, 1.0)]),
    ('trippy', 'Trails and warp', [('Trail', 0.3, 0.95), ('Warp', 0.0, 1.0)]),
    ('trail', 'Trails', [('Trail', 0.2, 0.97)]),
    ('warp', 'Warp', [('Warp', 0.0, 1.0)]),
    ('glow', 'Glow and bloom', [('Glow', 0.1, 0.9), ('Bloom', 0.0, 0.7)]),
    ('shape', 'Shape', [('Shape', 0.0, 1.0)]),
    ('glitch', 'Glitch: RGB split, scanlines, pixels',
     [('Rgbsplit', 0.0, 0.6), ('Scanlines', 0.0, 0.5), ('Pixelate', 0.0, 0.35)]),
    ('kaleido', 'Kaleido mirrors', [('Kaleido', 0, 10)]),
    ('mirror', 'Mirror mode', [('Mirror', None, None)]),
    ('posterize', 'Posterize', [('Posterize', 0.0, 0.8)]),
    ('invert', 'Invert', [('Invert', 0.0, 1.0)]),
    ('huerotate', 'Hue rotate', [('Huerotate', 0.0, 1.0)]),
    ('grain', 'Grain', [('Grain', 0.0, 0.7)]),
    ('pulse', 'Beat pulse', [('Pulse', 0.0, 1.0)]),
    ('videomix', 'Video amount', [('Videomix', 0.0, 1.0)]),
    ('videohue', 'Video colour', [('Videohue', 0.0, 1.0)]),
    ('videosat', 'Video saturation', [('Videosat', 0.0, 2.0)]),
    ('blend', 'Video blend mode', [('Videoblend', None, None)]),
]
_TARGETS = {k: pars for k, _, pars in FADER_TARGETS}
_fad = {'last': {}, 'idx': {}, 'home': {}, 'touch': 0.0, 'returning': None, 'learn': None, 'prev': {}}


def _status(c, text):
    if c.par.Faderstatus.eval() != text:
        c.par.Faderstatus = text


def _fader_chop():
    return J('faders_in')


def _fader_names(c):
    return c.par.Fadermap.eval().replace(',', ' ').split()


def _fader_value(chop, name, flip):
    ch = chop.chan(name) if chop is not None else None
    if ch is None:
        return None
    v = float(ch.eval())
    if v > 1.0:                                       # raw 0 to 127 if Normalize is off
        _fad['raw'] = True
    if _fad.get('raw'):
        v /= 127.0
    v = min(max(v, 0.0), 1.0)
    return 1.0 - v if flip else v


def _remember_home(c, pars):
    for name, _, _ in pars:
        if name not in _fad['home']:
            p = getattr(c.par, name, None)
            if p is not None:
                _fad['home'][name] = p.menuIndex if p.isMenu else p.eval()


def _apply_fader(c, i, v):
    pars = _TARGETS.get(getattr(c.par, 'Fader{}'.format(i)).eval(), [])
    _remember_home(c, pars)
    for name, lo, hi in pars:
        p = getattr(c.par, name, None)
        if p is None:
            continue
        if lo is None:                                # menu: split the fader into equal zones
            n = len(p.menuNames)
            pos = v * n
            cur = _fad['idx'].get((i, name), p.menuIndex)
            new = min(int(pos), n - 1)
            # a little stickiness so a fader resting on a border doesn't flicker
            if new > cur and pos - new < 0.15 or new < cur and new + 1 - pos < 0.15:
                new = cur
            _fad['idx'][(i, name)] = new
            if p.menuIndex != new:
                p.menuIndex = new
        else:
            _set(p, lo + (hi - lo) * v)


def fader_reset(now=None, glide=True):
    """Send everything the faders changed back to how it was before anyone touched them."""
    if not _fad['home']:
        return
    c = C()
    if glide and c.par.Faderreturn.eval() > 0:
        start = {}
        for name in _fad['home']:
            p = getattr(c.par, name)
            start[name] = p.menuIndex if p.isMenu else p.eval()
        _fad['returning'] = {'start': now or absTime.seconds, 'from': start}
        _status(c, 'gliding back')
    else:
        for name, v in _fad['home'].items():
            _set(getattr(c.par, name), v)
        fader_forget()
        _status(c, 'resting')


def fader_forget():
    """Presets and randomize call this: what they set becomes the new resting state."""
    _fad['home'] = {}
    _fad['idx'] = {}
    _fad['returning'] = None


def fader_learn():
    _fad['learn'] = []
    chop = _fader_chop()
    _fad['prev'] = {ch.name: float(ch.eval()) for ch in chop.chans()} if chop is not None else {}
    C().par.Faderstatus = 'Learning: move fader 1'
    say('Fader learn: move each fader in turn, fader 1 first')


def _learn_frame(c, chop):
    if chop is None:
        return
    found = _fad['learn']
    for ch in chop.chans():
        if 'ctrl' not in ch.name:
            continue
        v = float(ch.eval())
        old = _fad['prev'].get(ch.name)
        _fad['prev'][ch.name] = v
        if old is None or ch.name in found:
            continue
        if abs(v - old) > (2.0 if max(old, v) > 1.0 else 2.0 / 127):
            found.append(ch.name)
            if len(found) >= FADER_COUNT:
                c.par.Fadermap = ' '.join(found)
                _fad['learn'] = None
                _fad['last'] = {}
                _status(c, 'learned')
                say('Faders learned: ' + ' '.join(found))
                return
            _status(c, 'Learning: move fader {}'.format(len(found) + 1))


def fader_frame(c, now):
    chop = _fader_chop()
    if _fad['learn'] is not None:
        _learn_frame(c, chop)
        return
    names = _fader_names(c)
    flip = bool(c.par.Faderflip.eval())
    on = bool(c.par.Faderson.eval())
    moved = []
    for i in range(1, FADER_COUNT + 1):
        v = _fader_value(chop, names[i - 1], flip) if i <= len(names) else None
        if v is None:
            continue
        meter = getattr(c.par, 'Faderval{}'.format(i), None)
        if meter is not None and abs(meter.eval() - v) > 1e-4:
            meter.val = v
        last = _fad['last'].get(i)
        _fad['last'][i] = v
        if last is not None and abs(v - last) > 0.5 / 127:   # the first reading is just where it sits
            moved.append((i, v))

    if not on:
        if _fad['home'] and not _fad['returning']:
            fader_reset(now)
    elif moved and not _drop['on']:                  # drops own the sliders while they run
        _fad['touch'] = now
        _fad['returning'] = None
        for i, v in moved:
            _apply_fader(c, i, v)
    if _drop['on']:
        _fad['touch'] = max(_fad['touch'], now - 1.0)  # no reset in the middle of a drop
        return

    r = _fad['returning']
    if r:
        dur = max(c.par.Faderreturn.eval(), 0.01)
        x = min(1.0, (now - r['start']) / dur)
        e = x * x * (3 - 2 * x)
        for name, home in _fad['home'].items():
            p = getattr(c.par, name)
            if p.isMenu:
                if e >= 0.5:
                    p.menuIndex = int(home)
            else:
                _set(p, float(r['from'][name]) + (float(home) - float(r['from'][name])) * e)
        if x >= 1.0:
            fader_forget()
            _status(c, 'resting')
        return

    if _fad['home']:
        idle = now - _fad['touch']
        wait = c.par.Faderidle.eval()
        if idle > wait:
            fader_reset(now)
        else:
            _status(c, 'in use, resets in {}s'.format(int(wait - idle) + 1))
    elif not on:
        _status(c, 'off')
    elif chop is None or not _fad['last']:
        _status(c, 'waiting: move a fader')
    elif c.par.Faderstatus.eval() != 'learned':
        _status(c, 'resting')

_mp = {'state': None}


def _mp_par(comp, label):
    for p in comp.customPars:
        if p.label.strip().lower() == label:
            return p
    return None


def mediapipe_frame(c):
    """Keep the MediaPipe plugin in step with the Source and SpoutCam settings."""
    src = c.par.Source.eval()
    spout = bool(c.par.Spoutcam.eval())
    if (src, spout) == _mp['state']:
        return
    _mp['state'] = (src, spout)
    m = c.par.Aimask.eval()
    if not m:
        if src == 'hybrid':
            say('Hybrid needs the AI mask: link MediaPipe with Find AI mask first.')
        return
    comp = m.parent()
    while comp is not None and 'mediapipe' not in comp.name.lower():
        comp = comp.parent()
    if comp is None:
        return
    seg = _mp_par(comp, 'image segmentation')
    if seg is not None:
        seg.val = src in ('ai', 'hybrid')
    ov = _mp_par(comp, 'show overlays')
    if ov is not None:
        ov.val = False
    if spout:
        flip = _mp_par(comp, 'horizontal flip')      # we mirror both pictures ourselves, so the mask must match the raw camera
        if flip is not None:
            flip.val = False
        cam = _mp_par(comp, 'webcam')
        if cam is not None and cam.isMenu:
            pick = [n for n, l in zip(cam.menuNames, cam.menuLabels) if 'spout' in (n + l).lower()]
            if pick:
                cam.val = pick[0]
            else:
                say('SpoutCam is not showing in MediaPipe\'s webcam list yet. Register it with SpoutCamSettings, then restart TouchDesigner.')
    else:
        cam = _mp_par(comp, 'webcam')
        if cam is not None and cam.isMenu and 'spout' in str(cam.val).lower():
            real = [n for n, l in zip(cam.menuNames, cam.menuLabels) if 'spout' not in (n + l).lower()]
            if real:
                cam.val = real[0]                    # back to a real camera
    if not spout and src == 'hybrid':
        say('Hybrid needs both the camera picture and the AI mask at once: turn on Share camera via SpoutCam.')
    say('MediaPipe: ' + ('body mask on' if src in ('ai', 'hybrid') else 'plain camera for ' + src + ' mode')
        + (', fed by SpoutCam' if spout else ''))


def on_frame():
    c = C()
    now = absTime.seconds
    try:
        mediapipe_frame(c)
    except Exception as e:
        if not _mp.get('err'):
            say('MediaPipe switch problem: {}'.format(e))
            _mp['err'] = True
    try:
        beat_frame(c, now)
    except Exception as e:
        if not _beat.get('err'):
            say('Audio beat detection problem: {}'.format(e))
            _beat['err'] = True
    try:
        drop_frame(c, now)
    except Exception as e:
        _drop['on'] = False
        say('Drop problem: {}'.format(e))
    try:
        fader_frame(c, now)
    except Exception as e:
        if not _fad.get('err'):
            say('Fader box problem: {}'.format(e))
            _fad['err'] = True
    if not _vid['started']:
        if int(absTime.frame) % 120 == 0:               # retry now and then until clips appear
            next_clip(fade=False)
        return
    if _vid['fading']:
        x = min(1.0, (now - _vid['fade_start']) / max(c.par.Fadetime.eval(), 0.05))
        c.par.Videoxfade = x if _vid['to'] == 1 else 1.0 - x
        if x >= 1.0:
            _vid.update(fading=False, deck=_vid['to'], clip_start=_vid['fade_start'])
    elif now - _vid['clip_start'] > clip_seconds(_vid['current'], c):
        next_clip()


def clip_seconds(entry, c):
    """How long to show a clip: its own length (finishing the crossfade as it ends), or Clipbars bars at the BPM."""
    if c.par.Wholeclip.eval():
        try:
            dur = float((entry or {}).get('duration_s') or 0)
        except (TypeError, ValueError):
            dur = 0
        if dur > 0:
            return max(2.0, dur - c.par.Fadetime.eval())
    return max(1, c.par.Clipbars.eval()) * 4 * 60.0 / max(c.par.Bpm.eval(), 1.0)


def reload_library():
    _vid['mtime'] = None
    say(library_summary())
    next_clip()


# ---------- input routing ----------

def find_ai_mask(quiet=False):
    """Point Aimask at the MediaPipe plugin's segmentation image, wherever it was dropped in."""
    c = C()
    jam = J()
    best = None
    # The MediaPipe component's own output shows the body mask once segmentation is on and overlays are off
    for comp in op('/').findChildren(type=COMP, maxDepth=4):
        if 'mediapipe' in comp.name.lower() and not comp.path.startswith(jam.path):
            outs = comp.findChildren(type=outTOP, depth=1)
            if outs:
                best = (100, outs[0])
                break
    for o in ([] if best else op('/').findChildren(type=TOP, maxDepth=6)):
        if o.path.startswith(jam.path + '/'):
            continue
        n = o.path.lower()
        if o.name == 'seg_data' or 'segment' in n or 'mask' in n and 'mediapipe' in n:
            score = (o.name == 'seg_data') * 10 + ('mediapipe' in n) * 2 + ('out' in o.name.lower()) + (o.name.lower().endswith('segmentation'))
            if best is None or score > best[0]:
                best = (score, o)
    if best:
        c.par.Aimask = best[1].path
        c.par.Source = 'ai'
        say('AI mask: using ' + best[1].path)
    elif not quiet:
        say('No AI mask found. Drop the MediaPipe plugin into the project, turn on its segmentation, then press Find AI mask.')
    return best is not None


def on_pulse(name):
    actions = {
        'Calibrate': calibrate,
        'Clearbg': clear_background,
        'Savepreset': save_preset,
        'Loadpreset': lambda: apply_preset(int(C().par.Slot)),
        'Randomize': randomize,
        'Blackout': toggle_blackout,
        'Fullscreen': toggle_fullscreen,
        'Nextclip': next_clip,
        'Reloadlib': reload_library,
        'Drop': trigger_drop,
        'Findai': find_ai_mask,
        'Faderlearn': fader_learn,
        'Faderreset': lambda: fader_reset(glide=False),
    }
    if name in actions:
        actions[name]()


def on_key(channel_name):
    key = channel_name[-1:].lower()
    if key.isdigit() and key != '0':
        apply_preset(int(key))
    elif key == 'r':
        randomize()
    elif key == 'c':
        calibrate()
    elif key == 'x':
        clear_background()
    elif key == 'd':
        toggle_debug()
    elif key == 'b':
        toggle_blackout()
    elif key == 'f':
        toggle_fullscreen()
    elif key == 'l':
        next_look()
    elif key == 'v':
        next_clip()
    elif key == 'm':
        next_blend()
    elif key == 'a':
        next_autobeat()
    elif key == 'g':
        trigger_drop()
