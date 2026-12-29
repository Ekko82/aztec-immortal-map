"""Build the offline Mandarin search table from the Unicode 17.0 Unihan.zip archive.

Run python tools/readings.py /path/to/Unihan.zip after adding names.
See SOURCES.md and licenses/UNICODE-LICENSE.txt. No network is used.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import unicodedata
from zipfile import ZipFile

DATA = Path(__file__).resolve().parents[1] / 'data'


def name_chars():
    values = set()
    for name in ('story', 'gazetteer', 'landmarks'):
        rows = json.loads((DATA / (name + '.json')).read_text('utf8'))
        for row in rows['P'] if name == 'story' else rows:
            for key in ('name', 't', 'aliases'):
                values.update(row.get(key) or '')
    return values


def readings(archive):
    # Include characters a reader may *type*, even if absent from the atlas.
    names = name_chars()
    table = defaultdict(list)
    with ZipFile(archive) as z:
        for line in z.read('Unihan_Readings.txt').decode().splitlines():
            if '\tkMandarin\t' not in line:
                continue
            code, _, words = line.split('\t')
            char = chr(int(code[2:], 16))
            if char not in names and not char.encode('gb2312', 'ignore'):
                continue
            plain = unicodedata.normalize('NFD', words.lower().split()[0])
            key = re.sub('[\u0300-\u036f]', '', plain)
            if re.fullmatch('[a-z]+', key):
                table[key].append(char)
    return {k: ''.join(chars) for k, chars in sorted(table.items())}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    result = readings(parser.parse_args().archive)
    output = DATA / 'readings.json'
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print(output.name, len(result), 'groups,', sum(map(len, result.values())), 'characters')
