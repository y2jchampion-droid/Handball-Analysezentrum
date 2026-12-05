"""Wett-Tagebuch auswerten: Ergebnis, Gewinn und Closing Line Value (CLV) gegen die Pinnacle-Schlussquote.

Nur intern: Eingabe und Ausgabe liegen im privaten Repo, nichts davon gelangt auf die Seite.

    python3 scripts/wetten.py --out <Ordner des privaten Repos>

Eingabe  wetten/wetten.csv  (Semikolon getrennt)
  datum;heim;gast;markt;auswahl;linie;quote;einsatz;notiz
  markt   = sieg (1X2, Remis verliert) | handicap | tore
  auswahl = heim | gast (sieg, handicap) · ueber | unter (tore)
  linie   = Handicap aus Sicht der gewählten Mannschaft (z. B. -4.5) bzw. Torlinie (62.5); bei sieg leer
  einsatz = Einsatz in Euro (Standard 1)
Ausgabe  wetten/auswertung.csv (je Wette) und wetten/zusammenfassung.json

Schlussquote: zuerst odds/closing.json (letzter PinnOdds-Abruf vor Anpfiff), sonst odds/pinnacle_closing.json (OddsPapi).
Fair = ohne Marge (Zwei-Wege-Normierung). Gibt es die Linie der Wette bei Pinnacle zum Schluss nicht, wird die
ausgeglichenste Linie (Hauptlinie) genommen und die Wahrscheinlichkeit mit einer Normalverteilung (Tordifferenz ±4,25,
Torsumme ±6,1) auf die Linie der Wette umgerechnet; das steht dann in der Spalte clv_hinweis.
CLV = Quote / faire Schlussquote − 1.
"""
import argparse, csv, json, math, unicodedata
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'site' / 'data'
SD_M, SD_T = 4.25, 6.08
Phi = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))


def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return {w for w in s.replace('-', ' ').replace('!', ' ').split() if len(w) > 3}


def team_id(name, teams):
    n = norm(name)
    best = max(teams.items(), key=lambda kv: len(n & norm(kv[1])))
    return best[0] if n & norm(best[1]) else None


def no_vig(a, b):
    pa, pb = 1 / a, 1 / b
    return pa / (pa + pb)


def closing_for(bet, match, closing, pin_hist):
    """Faire Pinnacle-Schlusswahrscheinlichkeit für die Wette, plus Hinweis."""
    g = closing.get(match['spiel_id']) if match else None
    mk = bet['markt']
    if g:
        pin = g.get('pinnacle') or {}
        if mk == 'sieg':
            ml = pin.get('money_line') or {}
            if ml.get('home') and ml.get('away'):
                p = three_way(no_vig(ml['home'], ml['away']), bet['auswahl'])
                return p, 'Pinnacle Sieg, auf 3-Wege umgerechnet (Remis verliert)', g.get('fetchedAt')
        if mk == 'tore' and pin.get('totals'):
            L = float(bet['linie'])
            lines = {float(k): v for k, v in pin['totals'].items() if v.get('over') and v.get('under')}
            if lines:
                k = L if L in lines else min(lines, key=lambda x: abs(lines[x]['over'] - lines[x]['under'])); v = lines[k]
                p_over = no_vig(v['over'], v['under'])
                note = f'Pinnacle {k:g}'
                if k != L:
                    # Mittelwert so wählen, dass P(über k) = p_over, dann auf L umrechnen
                    mu = k - SD_T * inv_phi(1 - p_over)
                    p_over = 1 - Phi((L - mu) / SD_T)
                    note += f' → auf {L:g} umgerechnet'
                return (p_over if bet['auswahl'] == 'ueber' else 1 - p_over), note, g.get('fetchedAt')
        if mk == 'handicap' and pin.get('spreads'):
            L = float(bet['linie']); Lh = L if bet['auswahl'] == 'heim' else -L   # Linie aus Heimsicht
            lines = {float(k): v for k, v in pin['spreads'].items() if v.get('home') and v.get('away')}
            if lines:
                k = Lh if Lh in lines else min(lines, key=lambda x: abs(lines[x]['home'] - lines[x]['away'])); v = lines[k]
                p_home = no_vig(v['home'], v['away'])
                note = f'Pinnacle Heim {k:+g}'
                if k != Lh:
                    mu = -k - SD_M * inv_phi(1 - p_home)          # erwartete Heim-Tordifferenz
                    p_home = 1 - Phi((-Lh - mu) / SD_M)
                    note += f' → auf {Lh:+g} umgerechnet'
                return (p_home if bet['auswahl'] == 'heim' else 1 - p_home), note, g.get('fetchedAt')
    # Rückfall: OddsPapi-Historie
    if match and pin_hist:
        for sr, c in pin_hist.items():
            if c.get('start', '')[:10] == (match.get('anwurf_utc') or '')[:10] and norm(c.get('home')) & norm(match['heimteam']):
                if mk == 'sieg' and c.get('winner'):
                    p = three_way(no_vig(*c['winner']), bet['auswahl'])
                    return p, 'Pinnacle Sieg (OddsPapi), auf 3-Wege umgerechnet', c.get('start')
                if mk == 'tore' and c.get('totals'):
                    L = float(bet['linie']); lines = {float(k): v for k, v in c['totals'].items()}
                    k = L if L in lines else min(lines, key=lambda x: abs(lines[x][0] - lines[x][1])); po = no_vig(*lines[k])
                    if k != L:
                        mu = k - SD_T * inv_phi(1 - po); po = 1 - Phi((L - mu) / SD_T)
                    return (po if bet['auswahl'] == 'ueber' else 1 - po), f'Pinnacle {k:g} (OddsPapi)', c.get('start')
                if mk == 'handicap' and c.get('spreads'):
                    L = float(bet['linie']); Lh = L if bet['auswahl'] == 'heim' else -L
                    lines = {float(k): v for k, v in c['spreads'].items()}
                    k = Lh if Lh in lines else min(lines, key=lambda x: abs(lines[x][0] - lines[x][1])); ph = no_vig(*lines[k])
                    if k != Lh:
                        mu = -k - SD_M * inv_phi(1 - ph); ph = 1 - Phi((-Lh - mu) / SD_M)
                    return (ph if bet['auswahl'] == 'heim' else 1 - ph), f'Pinnacle Heim {k:+g} (OddsPapi)', c.get('start')
    return None, 'keine Pinnacle-Schlussquote', None


def three_way(p_home_2way, side):
    """Pinnacle bietet nur 2-Wege (Remis = Einsatz zurück). Für eine 1X2-Wette (Remis verliert) die Siegchance
    über die Tordifferenz-Verteilung (Normal, ±4,25) bestimmen: Mittelwert so, dass P(Heim | kein Remis) = p_home_2way."""
    lo, hi = -25.0, 25.0
    for _ in range(80):
        mu = (lo + hi) / 2
        ph, pa = 1 - Phi((0.5 - mu) / SD_M), Phi((-0.5 - mu) / SD_M)
        lo, hi = (mu, hi) if ph / (ph + pa) < p_home_2way else (lo, mu)
    return ph if side == 'heim' else pa


def inv_phi(p):
    lo, hi = -8.0, 8.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if Phi(mid) < p else (lo, mid)
    return (lo + hi) / 2


def settle(bet, match):
    if not match or match.get('status') != 'CONFIRMED' or match.get('heimtore') is None:
        return None
    hg, ag = match['heimtore'], match['auswaertstore']
    mk, a = bet['markt'], bet['auswahl']
    if mk == 'sieg':
        if hg == ag: return 'verloren'
        return 'gewonnen' if (hg > ag) == (a == 'heim') else 'verloren'
    if mk == 'handicap':
        d = (hg - ag if a == 'heim' else ag - hg) + float(bet['linie'])
    else:
        d = (hg + ag - float(bet['linie'])) * (1 if a == 'ueber' else -1)
    return 'gewonnen' if d > 0 else ('push' if d == 0 else 'verloren')


def run(out):
    wdir = out / 'wetten'
    src = wdir / 'wetten.csv'
    if not src.exists():
        print('Noch keine Wetten erfasst.'); return
    main = json.loads((DATA / 'main.json').read_text(encoding='utf-8'))
    teams = {t['id']: t['name'] for t in main['teams']}
    closing = json.loads((out / 'odds' / 'closing.json').read_text(encoding='utf-8')) if (out / 'odds' / 'closing.json').exists() else {}
    pin_hist = json.loads((out / 'odds' / 'pinnacle_closing.json').read_text(encoding='utf-8')) if (out / 'odds' / 'pinnacle_closing.json').exists() else {}
    rows = list(csv.DictReader(open(src, encoding='utf-8'), delimiter=';'))
    res = []
    for b in rows:
        h, g = team_id(b['heim'], teams), team_id(b['gast'], teams)
        cand = [mm for mm in main['matches'] if mm['homeId'] == h and mm['awayId'] == g]
        cand.sort(key=lambda mm: abs((datetime.fromisoformat((mm.get('anwurf_utc') or '2000-01-01T00:00:00')[:19]) - datetime.fromisoformat(b['datum'] + 'T12:00:00')).total_seconds()))
        match = cand[0] if cand else None
        q = float(b['quote'].replace(',', '.')); st = float((b.get('einsatz') or '1').replace(',', '.'))
        outc = settle(b, match)
        profit = None if outc is None else (st * (q - 1) if outc == 'gewonnen' else (0.0 if outc == 'push' else -st))
        pc, note, stamp = closing_for(b, match, closing, pin_hist)
        if pc and outc is None:
            note += ' · vorläufig (letzter Abruf vor Anpfiff steht noch aus)'
        fair = 1 / pc if pc else None
        res.append({**b, 'ergebnis': f"{match['heimtore']}:{match['auswaertstore']}" if outc else '', 'ausgang': outc or 'offen',
                    'gewinn': '' if profit is None else round(profit, 2), 'pinnacle_fair_schluss': round(fair, 3) if fair else '',
                    'clv': round(q / fair - 1, 4) if fair else '', 'clv_hinweis': note})
    keys = list(dict.fromkeys(k for r in res for k in r))
    with open(wdir / 'auswertung.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=keys, delimiter=';'); w.writeheader(); w.writerows(res)
    done = [r for r in res if r['ausgang'] != 'offen']
    clvs = [r['clv'] for r in res if r['clv'] != '']
    stake = sum(float((r.get('einsatz') or '1').replace(',', '.')) for r in done)
    summ = {'wetten': len(res), 'abgerechnet': len(done), 'gewonnen': sum(r['ausgang'] == 'gewonnen' for r in done),
            'gewinn_einheiten': round(sum(r['gewinn'] for r in done), 2), 'rendite': round(sum(r['gewinn'] for r in done) / stake, 4) if stake else None,
            'mit_clv': len(clvs), 'clv_schnitt': round(sum(clvs) / len(clvs), 4) if clvs else None,
            'clv_positiv': sum(c > 0 for c in clvs), 'stand': datetime.now().isoformat(timespec='minutes')}
    (wdir / 'zusammenfassung.json').write_text(json.dumps(summ, ensure_ascii=False, indent=1), encoding='utf-8')
    # öffentliches Log: nur Anzahl, keine Quoten oder Ergebnisse
    print(f"Wett-Tagebuch: {summ['wetten']} Wetten, {summ['abgerechnet']} abgerechnet, {summ['mit_clv']} mit Schlussquote.")


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True)
    run(Path(ap.parse_args().out))
