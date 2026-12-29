"""Lettore RSS personale: copia gli ultimi titoli ANSA nel database privato della famiglia.
I titoli non finiscono nel repository ne' sul sito: si leggono solo dopo l'accesso."""
import html, json, os, sys, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

FEED = 'https://www.ansa.it/sito/notizie/topnews/topnews_rss.xml'
KEY = 'AIzaSyDFQ926k9nvsg0ocW5gmbaxFyn--eHHN8o'
DB = 'https://bacheca-casa-236ed-default-rtdb.europe-west1.firebasedatabase.app'

def chiama(url, dati=None, metodo=None):
    r = urllib.request.Request(url, None if dati is None else json.dumps(dati).encode(), {'User-Agent': 'BachecaDiCasa/1.0 (lettore RSS personale)', 'Content-Type': 'application/json'}, method=metodo)
    with urllib.request.urlopen(r, timeout=30) as x:
        return x.read()

def titoli(xml):
    visti, out = set(), []
    for i in ET.fromstring(xml).iter('item'):
        t = ' '.join(html.unescape(i.findtext('title') or '').split())
        u = (i.findtext('link') or '').strip()
        try:
            o = int(parsedate_to_datetime(i.findtext('pubDate')).timestamp() * 1000)
        except Exception:
            continue
        if t and t.lower() not in visti:
            visti.add(t.lower())
            out.append({'t': t[:200], 'u': u if u.startswith('https://www.ansa.it/') else '', 'o': o})
    return sorted(out, key=lambda x: -x['o'])[:12]

if __name__ == '__main__':
    import time
    mail, pw = os.environ.get('BACHECA_EMAIL'), os.environ.get('BACHECA_PASSWORD')
    l = titoli(chiama(FEED))
    if not l:
        sys.exit('Nessun titolo letto')
    print('Titoli letti:', len(l))
    if not (mail and pw):
        print('Mancano i secret BACHECA_EMAIL e BACHECA_PASSWORD: non scrivo niente')
        sys.exit(0)
    try:
        tk = json.loads(chiama('https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=' + KEY, {'email': mail.strip(), 'password': pw, 'returnSecureToken': True}))['idToken']
        chiama(DB + '/casa/notizie.json?print=silent&auth=' + urllib.parse.quote(tk), {'t': int(time.time() * 1000), 'f': 'ANSA', 'l': l}, 'PUT')
    except urllib.error.HTTPError as e:
        sys.exit('Firebase ha risposto %s: controlla email e password nei secret' % e.code)
    print('Bacheca aggiornata')
    # Diagnosi: solo orari, mai titoli (il registro e' pubblico)
    from email.utils import formatdate
    n2 = json.loads(chiama(DB + '/casa/notizie2.json?auth=' + urllib.parse.quote(tk)))
    print('Sole nel database:', n2 and (formatdate(n2['t'] / 1000), 'titolo piu\' recente', formatdate(max(x['o'] for x in n2['l']) / 1000)))
    print('ANSA titolo piu\' recente:', formatdate(l[0]['o'] / 1000))
    for f in ('https://www.lastampa.it/rss/copertina.xml', 'https://www.ansa.it/sito/ansait_rss.xml', 'https://www.ansa.it/sito/notizie/cronaca/cronaca_rss.xml', 'https://www.ansa.it/sito/notizie/mondo/mondo_rss.xml'):
        try:
            r = urllib.request.Request(f, headers={'User-Agent': 'BachecaDiCasa/1.0 (lettore RSS personale)', 'Origin': 'https://puppy1978.github.io'})
            with urllib.request.urlopen(r, timeout=20) as x:
                d = sorted((parsedate_to_datetime(i.findtext('pubDate')).timestamp() for i in ET.fromstring(x.read()).iter('item') if i.findtext('pubDate')), reverse=True)
                print('FONTE', f, x.status, 'CORS', x.headers.get('Access-Control-Allow-Origin'), len(d), [formatdate(a)[5:25] for a in d[:5]])
        except Exception as e:
            print('FONTE', f, 'errore', type(e).__name__, getattr(e, 'code', ''))
