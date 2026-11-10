"""Wave 3 (2026-11-03, private): the whole Tennessee Code from the five bulk releases, by parse.py's rules.
parse.main() first (the first build: Constitution, Titles 39, 48, 66, byte for byte), then every other title, one
title at a time (all five releases of it), so memory stays small. Reads .cache only."""
import json, os, re, sys
from bs4 import BeautifulSoup
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import parse as P
from state_lib import key, norm, sha, text_of

FIRST = {'39', '48', '66'}


def title_acts(tnum, u, b):
    acts = {}
    s = BeautifulSoup(b.decode('utf-8', 'replace'), 'lxml')
    cnames = {}
    for h2 in s.find_all('h2'):
        m = re.match(r't(\d+)c(\d+[a-z]?)$', h2.get('id') or '')
        if m:
            cnames[m.group(2)] = re.sub(r'\s*\[Repealed\]\s*$', '', norm(h2.get_text(' ')))
    for h3 in s.find_all('h3'):
        m = P.SECID.match(h3.get('id') or '')
        if not m:
            continue
        _, ch, sec = m.groups()
        slug = f'title-{int(tnum):02d}-chapter-{key("", ch, 3)}'
        title = f'Tennessee Code, Title {int(tnum)}, {cnames.get(ch, f"Chapter {ch}")}'
        a = acts.setdefault(slug, (title, {}))
        k = key('sec', sec, 3)
        if k in a[1]:
            k += '-dup'
        a[1][k] = {'label': 'T.C.A. § ' + sec, 'kind': 'section', 'text': text_of(P.section_lines(h3))}
    return acts


def main():
    P.main()
    out = os.path.join(HERE, 'corpus.json')
    c = json.load(open(out, encoding='utf-8'))
    man = json.load(open(os.path.join(HERE, '.cache', 'manifest_all.json')))
    titles = sorted({re.match(r'gov\.tn\.tca\.title\.(\d+)\.html', f).group(1) for r in man['releases'] for f in r['files']
                     if re.match(r'gov\.tn\.tca\.title\.(\d+)\.html', f)} - FIRST, key=int)
    nver = 0
    for tnum in titles:
        per = []
        for rel in man['releases']:
            fn = f'gov.tn.tca.title.{tnum}.html'
            if fn not in rel['files']:
                continue
            u = rel['files'][fn]
            b = P.F.cached(u)
            per.append((rel, u, sha(b), title_acts(tnum, u, b)))
        for slug in sorted({s for *_, acts in per for s in acts}):
            versions, prev, title = [], None, ''
            for rel, u, h, acts in per:
                if slug not in acts or not acts[slug][1]:
                    continue
                title, units = acts[slug]
                if prev is not None and {k: v['text'] for k, v in units.items()} == {k: v['text'] for k, v in prev.items()}:
                    continue
                versions.append({'from': rel['date'], 'source_url': u, 'sha256': h, 'units': dict(sorted(units.items())),
                                 'note': f'Release {rel["release"]} of the Official Code of Tennessee Annotated, released {rel["date"]}.'})
                prev = units
            if not versions:
                continue
            nver += len(versions)
            c['acts'].append({'slug': slug, 'short': 'T.C.A. ' + slug.replace('title-', 'title ').replace('-chapter-', ' ch. '),
                              'title': title, 'url': versions[0]['source_url'], 'first_law': None, 'earlier_laws': [], 'versions': versions})
        print('title', tnum, len(c['acts']), flush=True)
    c['sources'][0]['notes'] = 'Constitution of Tennessee and every title of the Code, five releases from 2020-09-01 to 2021-05-21. The annotations in these files are not taken.'
    c['decisions'][3] = c['decisions'][3].replace('One act per chapter of Titles 39 (Criminal Offenses), 48 (Corporations) and 66 (Property)', 'One act per chapter of every title of the Code')
    c['decisions'].append('2026-11-10: every other title was added from the same five releases by the same rules (re-retrieved from the Internet Archive 2026-11-10); Titles 39, 48 and 66 and the Constitution are unchanged. The record is a 2020-2021 snapshot: the newest text is release 76 (2021-05-21), the Archive item holds no later release, the current Code is published only through LexisNexis (not used), and capitol.tn.gov did not answer from our network on 2026-11-10. Later Acts are not in this record.')
    c['decisions'].append('The Archive item has no Title 44 file in release 76 (the other four releases have it), so Title 44 stands as of release 75 (2021-02-04); a missing file is not read as a repeal.')
    with open(out + '.tmp', 'w', encoding='utf-8', newline='\n') as f:
        json.dump(c, f, ensure_ascii=False, indent=1)
        f.write('\n')
    os.replace(out + '.tmp', out)
    print('corpus.json:', len(c['acts']), 'acts', flush=True)


if __name__ == '__main__':
    main()
