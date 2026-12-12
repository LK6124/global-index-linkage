# -*- coding: utf-8 -*-
"""
全球六大指数联动看板 —— 数据抓取与生成
====================================================================
输出：docs/data.json   （供 docs/index.html 渲染）

标的与数据源（全部免费公开接口，无需 API Key）：
  伦敦金现货 XAU   : 新浪全球期货日线
  布伦特原油       : EIA 官方 Europe Brent Spot (RBRTE) 日报表
  美元指数 DXY     : 新浪外汇日线 DINIW（1985 年起）
  美债指数         : 新浪美股日线 TLH（iShares 10–20 年期美国国债 ETF）
  道琼斯 DJI       : 新浪美股日线 .DJI
  纳斯达克 IXIC    : 新浪美股日线 .IXIC

设计要点：
  * 归一化基期取「六条序列都有数据的第一个共同交易日」，保证同一张图上
    所有曲线从同一天、同一点位（=100）出发，可直接比较走势强弱。
  * 布伦特走 EIA dnav 日报表（无频率限制），末尾用新浪期货接续到最新交易日。
  * 任一数据源临时失败不会让整页挂掉：能降级就降级，实在不行才报错。
"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(ROOT, 'docs')
OUT = os.path.join(OUT_DIR, 'data.json')

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
HEADERS = {'User-Agent': UA, 'Referer': 'https://finance.sina.com.cn'}

SINA_US = ('https://stock.finance.sina.com.cn/usstock/api/jsonp.php/var%20t=/'
           'US_MinKService.getDailyK?symbol=')
SINA_FX = ('https://vip.stock.finance.sina.com.cn/forex/api/jsonp.php/var%20t=/'
           'NewForexService.getDayKLine?symbol=')
SINA_FUT = ('https://stock.finance.sina.com.cn/futures/api/jsonp.php/var%20t=/'
            'GlobalFuturesService.getGlobalFuturesDailyKLine?symbol=')
EIA_BRENT = ('https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=RBRTE&f=D')

TODAY = dt.date.today()
START = TODAY.replace(year=TODAY.year - 20)           # 前 20 年
YEARS = 20

LOG = []


def note(msg):
    print('[data] ' + msg, flush=True)
    LOG.append(msg)


def http_get(url, timeout=60, headers=None, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=headers or HEADERS)
            return urllib.request.urlopen(req, timeout=timeout).read()
        except Exception as exc:                        # noqa: BLE001
            last = exc
            if i < tries - 1:
                time.sleep(1.5 * (i + 1))
    raise last


def http_text(url, timeout=60, headers=None, tries=3):
    return http_get(url, timeout, headers, tries).decode('utf-8', 'replace')


# ---------------------------------------------------------------- 数据源
def sina_us(symbol):
    """新浪美股日线 -> [(date, close)]"""
    txt = http_text(SINA_US + symbol + '&_=' + str(int(time.time() * 1000)))
    m = re.search(r'\((\[.*\])\)', txt, re.S)
    if not m:
        raise RuntimeError('新浪美股解析失败: ' + symbol)
    out = []
    for r in json.loads(m.group(1)):
        try:
            v = float(r.get('c'))
        except (TypeError, ValueError):
            continue
        if v > 0:
            out.append((r['d'], v))
    return out


def sina_forex(symbol):
    """新浪外汇日线 -> [(date, close)]  字段 date,open,high,low,close"""
    txt = http_text(SINA_FX + symbol)
    m = re.search(r'var\s+t\("(.*?)"\)', txt, re.S) or re.search(r'\((.*)\)', txt, re.S)
    if not m:
        raise RuntimeError('新浪外汇解析失败: ' + symbol)
    out = []
    for chunk in m.group(1).split('|'):
        p = [x.strip().strip('"') for x in chunk.strip().split(',')]
        if len(p) < 5 or not re.match(r'^\d{4}-\d{2}-\d{2}$', p[0]):
            continue
        try:
            v = float(p[4])
        except ValueError:
            continue
        if v > 0:
            out.append((p[0], v))
    return out


def sina_futures(symbol):
    """新浪全球期货日线 -> [(date, close)]"""
    txt = http_text(SINA_FUT + symbol)
    m = re.search(r'\((\[.*\])\)', txt, re.S)
    if not m:
        return []
    out = []
    for r in json.loads(m.group(1)):
        try:
            v = float(r.get('close') or r.get('c'))
        except (TypeError, ValueError):
            continue
        if v > 0:
            out.append((r['date'], v))
    return out


MONTHS = {m: i for i, m in enumerate(
    ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
     'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], 1)}


def eia_brent():
    """EIA Europe Brent Spot 日报表 (HTML 周表) -> [(date, close)]"""
    html = http_text(EIA_BRENT, timeout=90)
    tabs = re.findall(r'<table[^>]*>(.*?)</table>', html, re.S | re.I)
    if not tabs:
        raise RuntimeError('EIA 页面无表格')
    tab = max(tabs, key=lambda t: t.count('<tr'))
    rows = re.findall(r'<tr[^>]*>(.*?)</tr>', tab, re.S | re.I)
    out = []
    for r in rows[1:]:
        cells = re.findall(r'<td[^>]*>(.*?)</td>', r, re.S | re.I)
        cells = [re.sub(r'<[^>]+>', '', c).replace('&nbsp;', ' ').strip() for c in cells]
        if not cells:
            continue
        m = re.search(r'(\d{4})\s+([A-Za-z]{3})-\s*(\d{1,2})', cells[0])
        if not m:
            continue
        mon = MONTHS.get(m.group(2).title())
        if not mon:
            continue
        try:
            start = dt.date(int(m.group(1)), mon, int(m.group(3)))
        except ValueError:
            continue
        for i, c in enumerate(cells[1:6]):
            c = c.strip()
            if not c or c in ('-', '--', 'NA', 'W'):
                continue
            try:
                v = float(c.replace(',', ''))
            except ValueError:
                continue
            if v > 0:
                out.append(((start + dt.timedelta(days=i)).isoformat(), v))
    if not out:
        raise RuntimeError('EIA 布伦特解析为空')
    out.sort()
    return out


def realtime():
    """实时报价（页面顶部滚动条用；失败不影响主图）"""
    out = {}
    try:
        txt = http_text('https://hq.sinajs.cn/list=hf_XAU,hf_OIL,DINIW',
                        timeout=20, headers={'User-Agent': UA,
                                             'Referer': 'https://finance.sina.com.cn'})
        for code, key, cn in (('hf_XAU', 'gold', '伦敦金'),
                              ('hf_OIL', 'brent', '布伦特原油'),
                              ('DINIW', 'dxy', '美元指数')):
            m = re.search(r'hq_str_' + code + r'="([^"]*)"', txt)
            if not m:
                continue
            p = m.group(1).split(',')
            try:
                if code == 'DINIW':
                    out[key] = {'price': float(p[1]),
                                'prev': float(p[7]) if len(p) > 7 else None,
                                'time': p[0], 'name': cn}
                else:
                    out[key] = {'price': float(p[0]), 'prev': float(p[7]),
                                'time': p[6], 'name': cn}
            except (ValueError, IndexError):
                continue
    except Exception:                                   # noqa: BLE001
        pass
    return out


# ---------------------------------------------------------------- 统计
def corr(a, b):
    pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    n = len(pairs)
    if n < 20:
        return None
    mx = sum(p[0] for p in pairs) / n
    my = sum(p[1] for p in pairs) / n
    sxy = sum((p[0] - mx) * (p[1] - my) for p in pairs)
    sxx = sum((p[0] - mx) ** 2 for p in pairs)
    syy = sum((p[1] - my) ** 2 for p in pairs)
    if sxx <= 1e-18 or syy <= 1e-18:
        return None
    return sxy / (sxx ** 0.5 * syy ** 0.5)


def daily_returns(vals):
    rets, prev = [], None
    for v in vals:
        if v is None:
            rets.append(None)
            continue
        rets.append(None if prev is None else v / prev - 1.0)
        prev = v
    return rets


def stats_for(vals):
    """年化收益、年化波动、最大回撤"""
    s = [v for v in vals if v is not None]
    if len(s) < 30:
        return {}
    r = [s[i] / s[i - 1] - 1.0 for i in range(1, len(s))]
    n = len(r)
    mean = sum(r) / n
    var = sum((x - mean) ** 2 for x in r) / (n - 1)
    vol = (var ** 0.5) * (252 ** 0.5) * 100
    years = n / 252.0
    total = s[-1] / s[0]
    cagr = (total ** (1.0 / years) - 1.0) * 100 if years > 0 and total > 0 else 0.0
    peak, mdd = s[0], 0.0
    for v in s:
        peak = max(peak, v)
        mdd = min(mdd, v / peak - 1.0)
    return {'cagr': round(cagr, 2), 'vol': round(vol, 2), 'mdd': round(mdd * 100, 1)}


# ---------------------------------------------------------------- 主流程
SERIES = [
    # key,    中文名,       英文名,                   单位,      颜色
    ('gold',  '伦敦金',      'London Gold Spot',       'USD/oz',  '#F2C14E'),
    ('brent', '布伦特原油',  'Brent Crude',            'USD/bbl', '#5B9BFF'),
    ('dxy',   '美元指数',    'US Dollar Index',        'index',   '#B983FF'),
    ('ust',   '美债指数',    'US Treasury 10-20Y',     'USD',     '#3DD6A8'),
    ('dji',   '道琼斯',      'Dow Jones Ind. Avg.',    'pts',     '#FF7A59'),
    ('ixic',  '纳斯达克',    'Nasdaq Composite',       'pts',     '#FF5C8A'),
]


def build():
    raw = {}
    try:
        raw['dji'] = sina_us('.DJI');            note('道琼斯 %d 行' % len(raw['dji']))
        raw['ixic'] = sina_us('.IXIC');          note('纳斯达克 %d 行' % len(raw['ixic']))
        raw['ust'] = sina_us('TLH');             note('美债TLH %d 行' % len(raw['ust']))
        raw['dxy'] = sina_forex('DINIW');        note('美元指数 %d 行' % len(raw['dxy']))
        raw['gold'] = sina_futures('XAU');       note('伦敦金 %d 行' % len(raw['gold']))
    except Exception as exc:                             # noqa: BLE001
        raise RuntimeError('核心行情源失败: %r' % (exc,))

    # 布伦特：EIA 现货为主；末尾用新浪 OIL 期货接续到最新交易日
    try:
        brent_eia = eia_brent()
        note('EIA 布伦特现货 %d 行 (%s ~ %s)'
             % (len(brent_eia), brent_eia[0][0], brent_eia[-1][0]))
    except Exception as exc:                             # noqa: BLE001
        note('EIA 布伦特失败: %r' % (exc,))
        brent_eia = []
    try:
        brent_fut = sina_futures('OIL')
        note('新浪布伦特期货 %d 行' % len(brent_fut))
    except Exception as exc:                             # noqa: BLE001
        note('新浪 OIL 失败: %r' % (exc,))
        brent_fut = []

    if brent_eia:
        eia_d = dict(brent_eia)
        splice = max(eia_d)
        merged = dict(eia_d)
        base_new = next((v for d, v in sorted(brent_fut) if d >= splice), None)
        if base_new:
            k = eia_d[splice] / base_new           # 消除期货/现货价差
            for d, v in brent_fut:
                if d > splice:
                    merged[d] = round(v * k, 2)
        raw['brent'] = sorted(merged.items())
    elif brent_fut:
        raw['brent'] = brent_fut
    else:
        raise RuntimeError('布伦特无任何可用数据')
    note('布伦特合并 %d 行，最新 %s = %.2f'
         % (len(raw['brent']), raw['brent'][-1][0], raw['brent'][-1][1]))

    # 裁到 20 年窗口
    start_s = START.isoformat()
    win = {}
    for k, rows in raw.items():
        w = [(d, v) for d, v in rows if d >= start_s]
        if not w:
            raise RuntimeError('序列在 20 年窗口内为空: ' + k)
        win[k] = w

    alldates = sorted({d for rows in win.values() for d, _ in rows})
    alldates = [d for d in alldates if dt.date.fromisoformat(d).weekday() < 5]

    by_date = {k: dict(win[k]) for k in win}
    filled = {}
    for k, d in by_date.items():
        vals, last = [], None
        for day in alldates:
            v = d.get(day)
            if v is not None:
                last = v
            vals.append(last)
        filled[k] = vals

    # 共同基期：六条序列都有真实数据的第一天
    base_idx = 0
    for i in range(len(alldates)):
        if all(filled[k][i] is not None for k in filled):
            base_idx = i
            break
    base_date = alldates[base_idx]

    # 裁掉基期之前的空档，让所有曲线从同一根 x 轴起点（=100）开始
    if base_idx:
        alldates = alldates[base_idx:]
        filled = {k: v[base_idx:] for k, v in filled.items()}
        base_idx = 0

    series, rets = [], {}
    for key, cn, en, unit, color in SERIES:
        vals = filled[key]
        base = vals[base_idx]
        norm = [round(v / base * 100.0, 2) for v in vals[base_idx:]]
        rets[key] = daily_returns(vals)
        item = {
            'key': key, 'name': cn, 'en': en, 'unit': unit, 'color': color,
            'base_value': round(base, 4),
            'last': round(vals[-1], 4),
            'last_norm': norm[-1],
            'change_pct': round((vals[-1] / base - 1.0) * 100, 2),
            'data': norm,
        }
        item.update(stats_for(vals[base_idx:]))
        series.append(item)
        note('%-10s 基期 %-12.4f 最新 %-12.4f 累计 %+7.1f%%  年化 %+.1f%%  波动 %.1f%%  回撤 %.1f%%'
             % (cn, base, vals[-1], item['change_pct'],
                item.get('cagr', 0), item.get('vol', 0), item.get('mdd', 0)))

    keys = [s['key'] for s in series]
    names = [s['name'] for s in series]

    def mat(from_idx):
        m = []
        for a in keys:
            row = []
            for b in keys:
                c = corr(rets[a][from_idx:], rets[b][from_idx:])
                row.append(None if c is None else round(c, 3))
            m.append(row)
        return m

    corr_all = mat(base_idx + 1)
    corr_1y = mat(max(base_idx + 1, len(alldates) - 252))

    RW = 60
    pairs = [('gold', 'brent'), ('gold', 'dxy'), ('dji', 'ixic'),
             ('dji', 'ust'), ('brent', 'dxy'), ('gold', 'dji')]
    name_of = {s['key']: s['name'] for s in series}
    rolling = []
    for a, b in pairs:
        ra, rb = rets[a], rets[b]
        vals = []
        for i in range(len(alldates)):
            if i < RW or i < base_idx:
                vals.append(None)
                continue
            c = corr(ra[i - RW + 1:i + 1], rb[i - RW + 1:i + 1])
            vals.append(None if c is None else round(c, 3))
        rolling.append({'a': a, 'b': b,
                        'label': name_of[a] + ' × ' + name_of[b],
                        'data': vals})

    payload = {
        'generated': dt.datetime.now().strftime('%Y-%m-%d %H:%M'),
        'generated_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
        'window_start': alldates[0],
        'window_end': alldates[-1],
        'base_date': base_date,
        'years': YEARS,
        'dates': alldates,
        'series': series,
        'corr': {'labels': names, 'keys': keys, 'all': corr_all, 'y1': corr_1y},
        'rolling': rolling,
        'rolling_window': RW,
        'realtime': realtime(),
        'note': ('六条指数均以 ' + base_date + ' 收盘价为 100 归一，同图直接比较强弱；'
                 '美债采用 iShares 10–20 年期美国国债 ETF(TLH) 价格，不含票息再投资；'
                 '布伦特为 EIA 现货价（近期以期货接续）。'),
        'log': LOG,
    }

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
    note('写出 data.json  %.1f KB  |  %s ~ %s  |  %d 交易日  |  基期 %s'
         % (os.path.getsize(OUT) / 1024.0, alldates[0], alldates[-1],
            len(alldates), base_date))
    return payload


if __name__ == '__main__':
    try:
        build()
    except Exception as exc:                             # noqa: BLE001
        import traceback
        traceback.print_exc()
        print('[data] 失败: %r' % (exc,), file=sys.stderr)
        sys.exit(1)
