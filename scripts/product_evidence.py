import argparse
import hashlib
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from copy import deepcopy
from pathlib import Path

import cv2
import numpy as np
from bs4 import BeautifulSoup
from scipy.signal import find_peaks

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'cad'))
import axis_ratio
import kinematics
import pack_profile

BUNDLE = ROOT / 'reference/beni-product-research'
URDF = ROOT / 'reference/repos/Open-Beni/assets/beni_base/urdf/beni.urdf'
OUTPUT = ROOT / 'docs/assets/beni-evidence/research.js'
MANIFEST = '1e50e3c5ada3aa0a98553a58c1693fc5d66f2326de6a70d1771d65f76b81a16a'
ARTICLE = '42947e8cd7dfa473d521d9d9e5fcbf4857663d005fa9d325c20b93d2854dc8af'
BANDS = ((1086, 1101), (1119, 1130), (1151, 1161))
ANCHORS = ((0, 138, 448), (100, 124, 444), (125, 146, 396), (136, 138, 284),
           (142, 146, 248), (151, 154, 214), (154, 152, 206), (156, 154, 204),
           (159, 156, 204), (166, 156, 220), (178, 152, 278), (189, 150, 316),
           (199, 146, 360), (216, 150, 440))


WITNESS = {
    4: [(0, '轮心基准'), (125, '离地上升'), (159, '最高采样点'), (216, '回到地面附近')],
    8: [(355, '机身侧倾', 68, 137), (393, '翻到侧面', 65, 139), (411, '弯形物升起', 68, 127),
        (441, '两条分开', 76, 136), (515, '一条落在踏步', 83, 132),
        (616, '另一条在下方', 153, 181), (718, '中阶直立', 62, 126)],
    9: [(311, '方形物贴近头顶', 80, 93), (332, '边缘倾斜', 73, 111), (338, '中间出现空隙', 72, 109),
        (347, '露出另一面', 68, 104), (401, '向左分离', 65, 133), (514, '翻落到底层', 124, 208),
        (676, '重新直立', 106, 208)],
    10: [(0, '开场已有方形物', 45, 117), (240, '腾空', 90, 111), (294, '中阶落脚', 85, 137),
         (366, '再次腾空', 90, 110), (438, '仍在中阶', 83, 138), (577, '退落下层', 73, 205)],
    11: [(79, '第一阶边缘', 90, 166), (145, '收腿蓄势', 85, 168), (175, '离开中阶', 81, 154),
         (205, '越过上沿', 79, 117), (245, '落脚上层', 79, 128), (314, '保持直立', 71, 131)],
    18: [(1184, '人仍在画内'), (1194, '镜头朝地'), (1200, '护栏转向'), (1232, '画面朝墙')],
    19: [(1184, '人仍在画内'), (1194, '镜头朝地'), (1200, '护栏转向'), (1232, '画面朝墙'), (1402, '手进入画面')]
}


def evidence_frames(row):
    out = []
    for n, label, *center in WITNESS.get(row['id'], ()):
        require(0 <= n < row['count'], 'missing footage')
        entry = dict(frame=n, label=label)
        if center:
            x, y = center
            x0 = max(0, min(x - 39, 189 - 78))
            y0 = max(0, min(y - 26, 336 - 52))
            roi = [round(coord * pixels / scale) for coord, pixels, scale in
                   zip((x0, y0, 78, 52), (row['w'], row['h']) * 2, (189, 336) * 2, strict=True)]
            roi[0] = min(row['w'] - roi[2], roi[0])
            require(0 <= roi[0] <= row['w'] - roi[2] and 0 <= roi[1] <= row['h'] - roi[3], 'crop bounds')
            entry['roi'] = roi
        out.append(entry)
    return out


def require(value, key):
    if not value:
        raise ValueError(key)


def digest(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def media(kind, rows, base):
    require([r['index'] for r in rows] == list(range(1, len(rows) + 1)), 'sequence')
    names = [r['relative_path'] for r in rows]
    require(len(set(names)) == len(rows), 'duplicate')
    out = []
    for i, row in enumerate(rows, 1):
        name = row['relative_path']
        path = base / name
        require(path.resolve().parent == (base / 'media' / kind).resolve()
                and name.startswith(f'media/{kind}/{i:02}-'), 'media id')
        require(path.is_file() and path.stat().st_size == row['bytes'], 'file length')
        require(digest(path) == row['sha256'], 'file content')
        item = dict(id=i, path=name, sha256=row['sha256'], size=row['bytes'])
        if kind == 'images':
            h, w = cv2.imread(str(path)).shape[:2]
            pw, ph = int(row['width']), int(row['height'])
            require(pw <= w and ph <= h and abs(ph - h * pw / w) <= 1, 'aspect')
            item.update(w=w, h=h, documentWidth=pw, documentHeight=ph)
        out.append(item)
    return out


def capture(path):
    cap = cv2.VideoCapture(str(path))
    require(cap.isOpened(), f'video {path.name}')
    return cap, cap.get(cv2.CAP_PROP_FPS), int(cap.get(cv2.CAP_PROP_FRAME_COUNT))


def video(row):
    cap, fps, count = capture(BUNDLE / row['path'])
    strength, prev, wheels, pts = [], None, [], []
    refs = {n: (x, y) for n, x, y in ANCHORS} if row['id'] == 4 else {}
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            n = len(strength)
            h, w = frame.shape[:2]
            pts.append(cap.get(cv2.CAP_PROP_POS_MSEC))
            if n in refs:
                small = cv2.resize(frame, (306, 544), interpolation=cv2.INTER_AREA)
                mono = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
                circles = cv2.HoughCircles(mono, cv2.HOUGH_GRADIENT, 1, 28,
                                           param1=80, param2=23, minRadius=35, maxRadius=45)
                require(circles is not None, 'wheel detection')
                match = [x for x in circles[0] if math.dist(x[:2], refs[n]) <= 5]
                require(len(match) == 1, 'wheel anchor')
                wheels.append([n, *[round(float(x), 2) for x in match[0]]])
            size = (round(w * 304 / max(w, h)), round(h * 304 / max(w, h)))
            mono = cv2.cvtColor(cv2.resize(frame, size, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
            energy = 0.
            if prev is not None:
                d = cv2.absdiff(prev, mono)
                energy = float(np.mean(d) + 2 * np.mean(np.maximum(d.astype(float) - 20., 0)))
            strength.append(energy)
            prev = mono
    finally:
        cap.release()
    require(len(strength) == count > 0 and fps > 0, 'frame count')
    pts_error = float(np.max(np.abs(np.array(pts) - np.arange(count) * 1000. / fps)))
    require(pts_error < 2, f'variable time {row["id"]} {pts_error}')
    chosen = [0, count - 1]
    bounds = np.linspace(1, count - 1, 17 if row['id'] <= 11 else 11).astype(int)
    for lo, hi in zip(bounds[:-1], bounds[1:]):
        slots = [j for j in range(lo, hi) if all(abs(j - u) > max(2, .13 * (hi - lo)) for u in chosen)]
        if slots:
            chosen.append(max(slots, key=lambda k: strength[k]))
    row.update(count=count, fps=fps, w=w, h=h, seconds=round(count / fps, 6),
               selected=sorted(set(chosen)), ptsErrorMs=round(pts_error, 5))
    if row["id"] in WITNESS:
        row["cues"] = evidence_frames(row)
    if refs:
        d = float(np.median([2 * p[3] for p in wheels]))
        height = wheels[0][2] - min(p[2] for p in wheels)
        row.update(centres=wheels, pixels=height, diameter=d, rise=round(height / d, 3))


def overlap(videos):
    a, fa, na = capture(BUNDLE / videos[17]['path'])
    b, fb, nb = capture(BUNDLE / videos[18]['path'])
    try:
        require(fa == fb and na < nb, 'clip order')
        values = []
        for _ in range(na):
            oa, x = a.read()
            ob, y = b.read()
            require(oa and ob and x.shape == y.shape, 'pair alignment')
            values.append(float(cv2.absdiff(x, y).mean()))
    finally:
        a.release()
        b.release()
    return dict(exact=values.count(0.), frames=na, seconds=na / fa,
                mean=round(float(np.mean(values)), 7), max=round(max(values), 6))


def rowscan(gray, bands=BANDS):
    scans = []
    for lo, hi in bands:
        strip = gray[lo:hi, 390:659].mean(axis=0)
        k, _ = find_peaks(strip, prominence=13, distance=6)
        scans.append(dict(lo=lo, hi=hi, line=strip.tolist(), x=(k + 390).tolist()))
    return scans


def judge_scans(scans):
    require(len(scans) == 3 and all(len(row['x']) == 20 for row in scans), 'contact count')
    require(tuple((s['lo'], s['hi']) for s in scans) == BANDS, 'wrong band')
    require(np.max(np.ptp([s['x'] for s in scans], axis=0)) <= 2, 'lateral offset')
    for s in scans:
        idx = np.arange(len(s['x']))
        slope, start = np.polyfit(idx, s['x'], 1)
        err = float(np.max(np.abs(np.array(s['x']) - slope * idx - start)))
        require(12.5 <= slope <= 13.2 and err <= 1.0, 'irregular pattern')
        s.update(step=round(float(slope), 4), error=round(err, 4))
        require((find_peaks(s['line'], prominence=13, distance=6)[0] + 390).tolist() == s['x'], 'samples')


def camera_ports():
    ports = {}
    for name in ('Sensor', 'ISP'):
        p = ROOT / 'cad/mfg_parts/head' / (name + '.json')
        pads = json.loads(p.read_bytes())['pads']
        jf = sorted((q for q in pads if q['ref'] == 'JF' and q['pin'].isdigit()), key=lambda q: q['x'])
        require(len(jf) == 27 and {int(q['pin']) for q in jf} == set(range(1, 28)), 'JF baseline')
        require(len({q['y'] for q in jf}) == len({q['layer'] for q in jf}) == 1, 'JF rows')
        require(all(q['basis'] == 'reconstruction' for q in jf), 'JF provenance')
        x = [q['x'] for q in jf]
        require(np.allclose(np.diff(x), .4), 'JF spacing')
        ports[name] = dict(x=x, y=jf[0]['y'], layer=jf[0]['layer'], step=round(x[1] - x[0], 4),
                           span=round(x[-1] - x[0], 4), nets=[q['net'] for q in jf],
                           pins=[int(q['pin']) for q in jf], sha256=digest(p))
    return ports


def battery(image, table):
    values = dict(table[1:])
    require(values['电池规格'] == '4INR19/66', 'cell label')
    volts, mah, energy, limit = [float(values[key].split()[0]) for key in
                                  ('标称电压', '额定容量', '额定能量', '充电限制电压')]
    trace = image[199:441, 115:135, 2].mean(axis=1)
    y = (find_peaks(trace, prominence=18, distance=17)[0] + 199).tolist()
    require(len(y) == len(pack_profile.CONTACT_Y) == 9, 'battery row count')
    return dict(y=y, volts=volts, mah=mah, printed=energy, limit=limit,
                product=round(volts * mah / 1000, 4), delta=round(energy - volts * mah / 1000, 4))


def angles(width, rows):
    pairs = []
    for mode, distance, fov, focal, ratio in rows[1:]:
        d = float(distance.split()[0])
        angle = 2 * math.degrees(math.atan(width / (2 * d)))
        f = 36 * d / width
        r = 100 * float(rows[1][1].split()[0]) / d
        require(round(angle, 1) == float(fov.rstrip('°')) and round(f, 1) == float(focal.split()[0])
                and round(r, 1) == float(ratio.rstrip('%')), 'EIS table')
        pairs.append(dict(mode=mode, cm=d, fov=round(angle, 3), focal=round(f, 3), percent=round(r, 3)))
    return pairs


def motion(body):
    require(digest(URDF) == '0ae2358102d5c538e9330272619a8ab72a0260cc0b639729a49c2fcdb42f9ac4',
            'OpenBeni model')
    tree = ET.parse(URDF)
    limits = {}
    for j in tree.iter('joint'):
        cap = j.find('limit')
        if cap is not None and cap.get('lower') is not None:
            limits[j.get('name')] = [round(math.degrees(float(cap.get(end))), 4) for end in ('lower', 'upper')]
    mass = sum(float(m.get('value')) for m in tree.iterfind('.//inertial/mass'))
    hip = float(re.search(r'同步带减速，减速比 *1:([\d.]+)', body)[1])
    knee = float(re.search(r'一级 *1:([\d.]+) *行星', body)[1])
    require((hip, knee) == (5.5, 6), 'ratio from teardown')
    return dict(hip=hip, knee=knee, modelHip=kinematics.DRIVEN / kinematics.DRIVER,
                driven=kinematics.DRIVEN, driver=kinematics.DRIVER, modelKnee=axis_ratio.RATIO,
                sun=axis_ratio.ZS, ring=axis_ratio.ZR, planet=axis_ratio.ZP, planets=axis_ratio.N,
                simulationMass=round(mass, 9), limits=limits)


def verify(r):
    require(r['revision'] == 815, 'revision')
    for k, n in (('images', 28), ('videos', 19)):
        require([x['id'] for x in r[k]] == list(range(1, n + 1)), 'coverage')
        require(all(x['path'].startswith(f'media/{k}/{x["id"]:02}-') for x in r[k]), 'media id')
    for v in r['videos']:
        require([0, v['count'] - 1] == [v['selected'][0], v['selected'][-1]]
                and v['selected'] == sorted(set(v['selected']))
                and abs(v['seconds'] - v['count'] / v['fps']) < 1e-5, 'timebase')
        require(v.get("cues", []) == evidence_frames(v), "clip landmarks")
    require(r["videos"][18]["cues"][:-1] == r["videos"][17]["cues"], "paired frames")
    dup = r['overlap']
    require(dup['exact'] / dup['frames'] > .98 and dup['max'] < 2 and dup['frames'] == r['videos'][17]['count'],
            'same event')
    judge_scans(r['scans'])
    s, i = r['ports']['Sensor'], r['ports']['ISP']
    require(s['nets'] == i['nets'] and s['pins'][::-1] == i['pins']
            and s['pins'] == list(range(1, 28)), 'mirrored JF')
    b = r['power']
    require((b['volts'], b['mah'], b['printed'], b['limit']) == (14.4, 2210, 31.83, 16.8)
            and b['product'] == round(b['volts'] * b['mah'] / 1000, 4)
            and b['delta'] == round(b['printed'] - b['product'], 4), 'battery label')
    for a in r['eis']:
        require(abs(a['fov'] - math.degrees(2 * math.atan(.5 * r['width'] / a['cm']))) <= .001, 'EIS angle')
    m = r['motion']
    require(m['hip'] == m['modelHip'] and m['knee'] != m['modelKnee']
            and 1 + m['ring'] / m['sun'] == m['modelKnee'], 'gear evidence')
    v = r['videos'][3]
    require([t[0] for t in v['centres']] == [t[0] for t in ANCHORS]
            and math.isclose(v['pixels'], v['centres'][0][2] - min(t[2] for t in v['centres']))
            and abs(v['rise'] - v['pixels'] / v['diameter']) < .001, 'vertical projection')


def evaluate():
    require(digest(BUNDLE / 'manifest.json') == MANIFEST and digest(BUNDLE / 'index.html') == ARTICLE, 'bundle')
    src = json.loads((BUNDLE / 'manifest.json').read_bytes())
    html = BeautifulSoup((BUNDLE / 'index.html').read_bytes(), 'html.parser')
    body = ' '.join(html.stripped_strings)
    tables = [[[q.get_text(strip=True) for q in tr.select('th,td')] for tr in t.select('tr')]
              for t in html.select('table')]
    require(len(tables) == src['counts']['tables'] + 1, 'table count')
    imgs = media('images', src['images'], BUNDLE)
    vids = media('videos', src['videos'], BUNDLE)
    names = {p.relative_to(BUNDLE).as_posix() for p in (BUNDLE / 'media').rglob('*') if p.is_file()}
    require(names == {r['path'] for r in imgs + vids}, 'unindexed media')
    gray = cv2.imread(str(BUNDLE / imgs[27]['path']))
    scans = rowscan(cv2.cvtColor(gray, cv2.COLOR_BGR2GRAY).astype(float))
    judge_scans(scans)
    width = int(re.search(r'横向 *(\d+) *cm *的参照范围', body)[1])
    r = dict(revision=src['source_revision'], counts=src['counts'], images=imgs, videos=vids,
             scans=scans, width=width, eis=angles(width, tables[8]), accelerations=tables[4],
             power=battery(cv2.imread(str(BUNDLE / imgs[8]['path'])), tables[2]),
             motion=motion(body), ports=camera_ports())
    for v in vids:
        video(v)
        print(v['id'], v['count'], v['ptsErrorMs'], flush=True)
    r['overlap'] = overlap(vids)
    verify(r)
    return r


def rejected(expect, action):
    try:
        action()
    except ValueError as e:
        if str(e) == expect:
            return
        raise
    raise AssertionError(expect)


def selftest(r):
    tests = [
        ('contact count', lambda q: q['scans'][1]['x'].pop(9)),
        ('lateral offset', lambda q: q['scans'][2].update(x=[v + 13 for v in q['scans'][2]['x']])),
        ('wrong band', lambda q: q['scans'].__setitem__(2, q['scans'][1])),
        ('samples', lambda q: q['scans'][1].update(line=[0.] * len(q['scans'][1]['line']))),
        ('coverage', lambda q: q['videos'].pop(0)),
        ('media id', lambda q: q['videos'][3].update(path=q['videos'][4]['path'])),
        ('timebase', lambda q: q['videos'][7].update(fps=q['videos'][7]['fps'] * 8)),
        ('same event', lambda q: q['overlap'].update(exact=0)),
        ('clip landmarks', lambda q: q['videos'][8]['cues'][2].update(frame=311)),
        ('clip landmarks', lambda q: q['videos'][9]['cues'][0].update(label='第二次抛出')),
        ('clip landmarks', lambda q: q['videos'][7]['cues'][2]['roi'].__setitem__(0, 0)),
        ('mirrored JF', lambda q: q['ports']['ISP']['nets'].reverse()),
        ('battery label', lambda q: q['power'].update(product=q['power']['printed'])),
        ('gear evidence', lambda q: q['motion'].update(knee=q['motion']['modelKnee'])),
        ('EIS angle', lambda q: q['eis'][0].update(fov=155)),
        ('vertical projection', lambda q: q['videos'][3].update(pixels=22)),
    ]
    for reason, change in tests:
        bad = deepcopy(r)
        change(bad)
        require(bad != r, 'injection')
        rejected(reason, lambda: verify(bad))
    if BUNDLE.is_dir():
        g = cv2.cvtColor(cv2.imread(str(BUNDLE / r['images'][27]['path'])), cv2.COLOR_BGR2GRAY).astype(float)
        rejected('contact count', lambda: judge_scans(rowscan(g, BANDS[:2] + ((1162, 1174),))))
        row = dict(index=1, relative_path=r['images'][0]['path'], bytes=r['images'][0]['size'], sha256='0' * 64)
        rejected('file content', lambda: media('images', [row], BUNDLE))
        row.update(relative_path='media/images/01-absent.jpg')
        rejected('file length', lambda: media('images', [row], BUNDLE))
        print('local rejects', 3)
    print('table rejects', len(tests))


def main():
    cli = argparse.ArgumentParser()
    group = cli.add_mutually_exclusive_group()
    group.add_argument('--write', action='store_true')
    group.add_argument('--snapshot', action='store_true')
    cli.add_argument('--selftest', action='store_true')
    args = cli.parse_args()
    prefix = 'window.beniField='
    cv2.setNumThreads(1)
    if args.snapshot:
        text = OUTPUT.read_text(encoding='utf8')
        require(text.startswith(prefix), 'wrapper')
        r = json.loads(text[len(prefix):])
        require(camera_ports() == r['ports'], 'stale JF')
        verify(r)
        print('snapshot only')
    else:
        r = evaluate()
    if args.selftest or args.write:
        selftest(r)
    payload = prefix + json.dumps(r, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n'
    if args.write:
        OUTPUT.write_text(payload, encoding='utf8', newline='\n')
    require(OUTPUT.read_text(encoding='utf8') == payload, 'stale evidence')
    print('frames', sum(v['count'] for v in r['videos']), 'selected', sum(len(v['selected']) for v in r['videos']))
    print('pixels', r['videos'][3]['pixels'], r['videos'][3]['diameter'], 'ratios', r['motion'])
    print('columns', [(s['step'], s['error']) for s in r['scans']], r['overlap'])


if __name__ == '__main__':
    main()
