"""Render measured-data vector figures with system Cairo; no experiments."""
import json
import math
from pathlib import Path
import cairo

O = Path(__file__).resolve().parent
D = json.loads((O / 'recomputed_analysis.json').read_text())
F = O / 'figures'
F.mkdir(exist_ok=True)
SUBJECTS = list(D['aliases'])
ARMS = ['CLEAN', 'NOISY_05', 'NOISY_10', 'NOISY_20']
NAMES = ['CLEAN', '5%', '10%', '20%']
COLORS = [(0.12, 0.27, 0.42), (0.12, 0.48, 0.61), (0.78, 0.42, 0.10), (0.63, 0.18, 0.25)]


def text(c, x, y, s, size=15, color=(0.12, 0.15, 0.19), bold=False):
    c.set_source_rgb(*color)
    c.select_font_face('DejaVu Sans', cairo.FONT_SLANT_NORMAL,
                       cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size)
    c.move_to(x, y)
    c.show_text(str(s))


def line(c, x, y, xx, yy, color=(0.8, 0.82, 0.84), width=1, dash=None):
    c.set_source_rgb(*color); c.set_line_width(width); c.set_dash(dash or [])
    c.move_to(x, y); c.line_to(xx, yy); c.stroke(); c.set_dash([])


def dot(c, x, y, color, radius=5):
    c.set_source_rgb(*color); c.arc(x, y, radius, 0, 2 * math.pi); c.fill()


def emit(name, width, height, draw):
    for ext in ['svg', 'pdf', 'png']:
        path = F / (name + '.' + ext)
        assert not path.exists()
        if ext == 'svg': surface = cairo.SVGSurface(str(path), width, height)
        elif ext == 'pdf': surface = cairo.PDFSurface(str(path), width, height)
        else: surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width * 2, height * 2)
        c = cairo.Context(surface)
        if ext == 'png': c.scale(2, 2)
        c.set_source_rgb(1, 1, 1); c.paint(); draw(c)
        if ext == 'png': surface.write_to_png(str(path))
        surface.finish()


def completion(c):
    text(c, 35, 40, 'Completion of the frozen prospective learning grid', 24, bold=True)
    text(c, 35, 68, 'VERIFIED / planned attempts; failed attempts retain their recorded terminal outcomes', 15)
    x0, y0, cw, rh = 335, 130, 170, 67
    for a, label in enumerate(NAMES): text(c, x0 + a * cw + 48, 111, label, 17, bold=True)
    for i, sid in enumerate(SUBJECTS):
        text(c, 35, y0 + i * rh + 39, D['aliases'][sid], 16)
        for a, arm in enumerate(ARMS):
            r = next(x for x in D['completion_rows'] if x['subject'] == sid and x['arm'] == arm)
            v = r['completion_fraction']
            c.set_source_rgb(0.94 - .75 * v, 0.96 - .52 * v, 0.97 - .38 * v)
            c.rectangle(x0 + a * cw, y0 + i * rh, cw - 7, rh - 7); c.fill()
            text(c, x0 + a * cw + 30, y0 + i * rh + 26, f"{r['verified']}/{r['planned']}", 17, bold=True)
            text(c, x0 + a * cw + 30, y0 + i * rh + 47, f'{100*v:.1f}%', 14)
    text(c, 35, 650, '832 prospective attempts; 8 older cohort cells remain separate. No historical learning-result reuse.', 14)
    text(c, 35, 674, 'Four families, seven fixed source configurations. Completed IVP case study is not pooled.', 14)


def panel(c, title, key, baseline=False):
    text(c, 35, 35, title, 24, bold=True)
    text(c, 35, 61, 'Points: run-wise means; bars: sample SD (descriptive, not confidence intervals)', 14)
    for idx, sid in enumerate(SUBJECTS):
        col, row = idx % 2, idx // 2
        left, top, w, h = 90 + col * 610, 115 + row * 245, 460, 145
        text(c, left - 30, top - 15, D['aliases'][sid], 16, bold=True)
        for tick in [0, .25, .5, .75, 1]:
            y = top + (1 - tick) * h
            line(c, left, y, left + w, y)
            text(c, left - 44, y + 5, f'{tick:.2f}', 12)
        if baseline:
            b = next(x for x in D['dataset_rows'] if x['subject'] == sid)['always_pass_accuracy']
            line(c, left, top + (1 - b) * h, left + w, top + (1 - b) * h, (.3, .3, .3), 1.5, [5, 4])
        for ai, arm in enumerate(ARMS):
            xx = left + 42 + ai * 125
            r = next(x for x in (D['quality_rows'] if baseline else D['cost_rows']) if x['subject'] == sid and x['arm'] == arm)
            value, sd, n = r[key + '_mean'], r[key + '_sd'], r[key + '_n']
            text(c, xx - 23, top + h + 21, NAMES[ai], 12)
            text(c, xx - 23, top + h + 40, f'n={n}', 12)
            if value is None:
                text(c, xx - 21, top + 78, 'NA', 13)
                continue
            yy = top + (1 - value) * h
            if sd is not None:
                hi, lo = max(0, value - sd), min(1, value + sd)
                line(c, xx, top + (1 - lo) * h, xx, top + (1 - hi) * h, COLORS[ai], 2)
            dot(c, xx, yy, COLORS[ai])
        if not baseline:
            for ai, assigned in enumerate([0, .05, .1, .2]):
                xx = left + 42 + ai * 125
                line(c, xx - 11, top + (1 - assigned) * h, xx + 11, top + (1 - assigned) * h, (.25, .25, .25), 2)
    text(c, 705, 945, 'NA = no independently VERIFIED oracle.' if baseline else 'All attempts with defined noise denominator.', 14)
    text(c, 705, 972, 'Dashed line = always-PASS accuracy.' if baseline else 'Black ticks = assigned flip probability.', 14)
    text(c, 35, 1102, 'Each panel uses its own frozen 64-input source-agreement population; individual inputs are not pooled.', 14)


def pairs(c):
    text(c, 35, 38, 'Matched conditional accuracy: noisy minus CLEAN', 24, bold=True)
    text(c, 35, 65, 'Dots: complete-pair mean; thin bars: SD; dashed ranges: worst-case missing-pair bounds, not confidence intervals', 14)
    shown = [s for s in SUBJECTS if s.startswith('Codeflaws') or s.startswith('QuixBugs')]
    for a, arm in enumerate(ARMS[1:]):
        left, top, width = 165 + a * 405, 150, 300
        text(c, left + 100, 112, NAMES[a + 1], 20, bold=True)
        for tick in [-1, -.5, 0, .5, 1]:
            xx = left + (tick + 1) / 2 * width
            line(c, xx, top - 20, xx, top + 3 * 110 - 20, width=2 if tick == 0 else 1)
            text(c, xx - 18, top + 3 * 110 + 10, str(tick), 12)
        for i, sid in enumerate(shown):
            y = top + i * 110 + 20
            p = next(p for p in D['pair_rows'] if p['subject'] == sid and p['arm'] == arm)
            trans = lambda v: left + (v + 1) / 2 * width
            line(c, trans(p['worst_case_bound_low']), y, trans(p['worst_case_bound_high']), y, COLORS[a + 1], 2, [5, 3])
            v, sd = p['accuracy_delta_mean'], p['accuracy_delta_sd']
            if sd is not None: line(c, trans(max(-1, v - sd)), y, trans(min(1, v + sd)), y, COLORS[a + 1], 1)
            dot(c, trans(v), y, COLORS[a + 1])
            text(c, left + 38, y + 31, f"n={p['verified_quality_pairs']}; missing={p['missing_quality_pairs']}", 13)
            if a == 0: text(c, 20, y - 13, D['aliases'][sid], 13)
    text(c, 35, 560, 'All four IntroClass subjects have no verified CLEAN oracle: zero complete conditional-accuracy pairs.', 15)
    text(c, 35, 586, 'Their full-grid sensitivity bounds are [-1, 1]; no conditional accuracy effect can be estimated.', 15)
    text(c, 35, 612, '221 / 624 prospective quality pairs observed; 624 / 624 terminal pairs support paired completion.', 15)


emit('01_completion', 1050, 710, completion)
emit('02_conditional_accuracy', 1280, 1140, lambda c: panel(c, 'Conditional source-agreement accuracy among VERIFIED oracles', 'accuracy', True))
emit('03_paired_accuracy', 1390, 650, pairs)
emit('04_realized_noise', 1280, 1140, lambda c: panel(c, 'Realized noise across all attempted learning runs', 'realized_noise'))
print('Rendered four figures in SVG, PDF and 2x PNG using Cairo; no experimental randomness.')
