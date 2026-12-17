"""The interface's language files (web/i18n): every language complete, and its placeholders and markup intact."""

import json
import re
from collections import Counter

import pytest

from botw_progress import build_outfits, gamelang, server
from botw_progress.paths import WEB

I18N = WEB / 'i18n'
SOURCE = gamelang.DEFAULT
# Thai has no file yet: the interface stays in English. English (UK) is the same as the source.
NO_FILE = {'THth', 'EUen'}
TRANSLATED = sorted(set(gamelang.LANGUAGES) - NO_FILE - {SOURCE})
# A key with one of these endings is a plural form (`tn` in app.js, Intl.PluralRules). Languages that don't have
# exactly `one` and `other` for the numbers the app shows:
PLURAL = re.compile(r'\.(zero|one|two|few|many|other)$')
PLURAL_FORMS = {'EUru': {'one', 'few', 'many', 'other'}} | {c: {'other'} for c in ('JPja', 'KRko', 'CNzh', 'TWzh')}


def flat(table, prefix=''):
    """{'key': text, 'table|key': text}, without the notes (_about)."""
    out = {}
    for key, value in table.items():
        if isinstance(value, dict):
            out |= flat(value, f'{key}|')
        elif not key.startswith('_'):
            out[prefix + key] = value
    return out


def no_duplicates(pairs):
    repeated = [k for k, n in Counter(k for k, _ in pairs).items() if n > 1]
    assert not repeated, f'keys written twice: {repeated}'
    return dict(pairs)


def load(code):
    return flat(json.loads((I18N / f'{code}.json').read_text(encoding='utf-8'), object_pairs_hook=no_duplicates))


def expected_keys(code):
    """The source's keys, with the plural forms this language has."""
    out = set()
    for key in load(SOURCE):
        if PLURAL.search(key):
            out |= {PLURAL.sub(f'.{form}', key) for form in PLURAL_FORMS.get(code, {'one', 'other'})}
        else:
            out.add(key)
    return out


def source_text(key):
    source = load(SOURCE)
    return source[key] if key in source else source[PLURAL.sub('.other', key)]


def markup(text):
    """What a translation has to keep: {placeholders}, tags with their attributes, entities and code."""
    found = re.findall(r'\{\w+\}|<[^>]+>|&\w+;', text) + re.findall(r'<code>.*?</code>', text)
    return Counter(found)


def test_every_file_is_a_language_of_the_game():
    assert {f.stem for f in I18N.glob('*.json')} == {SOURCE, *TRANSLATED}


@pytest.mark.parametrize('code', TRANSLATED)
def test_no_unknown_keys(code):
    assert sorted(load(code).keys() - expected_keys(code)) == []


@pytest.mark.parametrize('code', TRANSLATED)
def test_no_missing_keys(code):
    have = set(load(code))
    parent = server.I18N_PARENT.get(code)
    if parent:
        have |= set(load(parent))
    assert sorted(expected_keys(code) - have) == []


@pytest.mark.parametrize('code', TRANSLATED)
def test_placeholders_and_markup_are_the_source_s(code):
    wrong = {key: text for key, text in load(code).items() if markup(text) != markup(source_text(key))}
    assert wrong == {}


@pytest.mark.parametrize('code', TRANSLATED)
def test_no_empty_texts(code):
    assert [key for key, text in load(code).items() if not text.strip()] == []


@pytest.mark.parametrize('code', sorted(server.I18N_PARENT.keys() - NO_FILE))
def test_a_regional_file_only_has_what_differs(code):
    parent = load(server.I18N_PARENT[code])
    assert [key for key, text in load(code).items() if parent[key] == text] == []


def test_the_page_only_uses_keys_that_exist():
    script = re.sub(r'^\s*//.*$', '', (WEB / 'app.js').read_text(encoding='utf-8'), flags=re.M)
    page = (WEB / 'index.html').read_text(encoding='utf-8')
    used = set(re.findall(r"\bt\('([\w.]+\w)'", script)) | set(re.findall(r'data-i18n(?:-[\w-]+)?="([^"]+)"', page))
    used |= {f'{key}.other' for key in re.findall(r"\btn\('([\w.]+)'", script)}
    assert sorted(used - load(SOURCE).keys()) == []


def test_the_outfit_labels_the_build_writes_can_be_translated():
    labels = {*build_outfits.SETS.values(), *build_outfits.AMIIBO.values(), build_outfits.DIVINE_HELMS_SET}
    labels |= {text for text, _ in build_outfits.HINTS.values()} | {build_outfits.DLC1, build_outfits.DLC2_HELM}
    assert sorted(labels - {k.removeprefix('data|') for k in load(SOURCE) if k.startswith('data|')}) == []


def write(folder, code, table):
    (folder / f'{code}.json').write_text(json.dumps(table), encoding='utf-8')


@pytest.fixture
def made_up_languages(tmp_path, monkeypatch):
    folder = tmp_path / 'i18n'
    folder.mkdir()
    write(folder, 'USen', {'_about': 'note', 'a': 'A', 'b': 'B', 'server': {'Oh.': 'Oh.', 'No.': 'No.'}})
    write(folder, 'EUfr', {'a': 'A (fr)', 'b': 'B (fr)', 'server': {'Oh.': 'Oh (fr).'}})
    write(folder, 'USfr', {'b': 'B (ca)'})
    monkeypatch.setattr(server, 'WEB', tmp_path)


@pytest.mark.usefixtures('made_up_languages')
def test_a_regional_language_falls_back_to_its_parent_then_to_english():
    assert server.ui_strings('USfr') == {
        'lang': 'USfr',
        'locale': 'fr-CA',
        'strings': {'a': 'A (fr)', 'b': 'B (ca)', 'server': {'Oh.': 'Oh (fr).', 'No.': 'No.'}},
    }


@pytest.mark.usefixtures('made_up_languages')
def test_a_language_without_a_file_is_in_english():
    assert server.ui_strings('THth')['strings']['a'] == 'A'


@pytest.mark.usefixtures('made_up_languages')
def test_the_server_s_own_texts_are_translated_or_kept():
    assert server.translated('Oh.', 'USfr') == 'Oh (fr).'
    assert server.translated('Not in the table.', 'USfr') == 'Not in the table.'
