"""只读本地 EPUB 的章号和正文统计。每份线性 XHTML 文档最多算一章。"""
import argparse
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import posixpath
import re
from urllib.parse import unquote, urlsplit
from xml.etree.ElementTree import TreeBuilder
from xml.parsers import expat
import zipfile


def invalid(*_):
    raise ValueError


def xml(data):
    # 允许 EPUB 2 常见的 XHTML PUBLIC 声明。绝不取外部 DTD，也不展开自定义实体。
    parser = expat.ParserCreate()
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    parser.ExternalEntityRefHandler = parser.EntityDeclHandler = invalid
    parser.SkippedEntityHandler = invalid
    tree = TreeBuilder()
    parser.StartElementHandler = lambda name, attrs: tree.start(name.split(':')[-1], attrs)
    parser.EndElementHandler = lambda name: tree.end(name.split(':')[-1])
    parser.CharacterDataHandler = tree.data
    parser.Parse(data, True)
    return tree.close()


def member(base, href):
    url = urlsplit(href)
    path = unquote(url.path, errors='strict')
    if url.scheme or url.netloc or url.query or not path or '\\' in path or path.startswith('/'):
        invalid()
    name = posixpath.normpath(posixpath.join(base, path))
    if name in ('.', '..') or name.startswith('../'):
        invalid()
    return name


def documents(book):
    if any(f.flag_bits & 1 or f.filename == 'META-INF/encryption.xml' for f in book.infolist()):
        invalid()
    budget = 128 * 1024 * 1024

    def read(name):
        nonlocal budget
        size = book.getinfo(name).file_size
        budget -= size
        if size > 8 * 1024 * 1024 or budget < 0:
            invalid()
        return xml(book.read(name))

    root = read('META-INF/container.xml').find('rootfiles/rootfile')
    opf = member('', root.attrib['full-path'])
    base, package = posixpath.dirname(opf), read(opf)
    manifest = {i.attrib['id']: i for i in package.findall('manifest/item')}
    covers = {member(base, ref.attrib['href']) for ref in package.findall('guide/reference')
              if ref.get('type') == 'cover'}
    for pos, ref in enumerate(package.findall('spine/itemref'), 1):
        if ref.get('linear') == 'no':
            continue
        item = manifest[ref.attrib['idref']]
        if 'nav' in item.get('properties', '').split() or item.get('media-type') not in (
                'application/xhtml+xml', 'text/html'):
            continue
        name = member(base, item.attrib['href'])
        if name not in covers and item.get('id', '').lower() not in ('cover', 'coverpage'):
            yield pos, read(name)


def number(title):
    match = re.match(r'^\s*第?\s*([0-9０-９]{1,6}|[零〇一二两兩三四五六七八九十百千]{1,12})\s*章', title)
    if not match:
        return None
    word = match[1]
    if word.isdecimal():
        return int(word)
    total = digit = 0
    for ch in word.replace('〇', '零').replace('两', '二').replace('兩', '二'):
        unit = {'十': 10, '百': 100, '千': 1000}.get(ch)
        if unit:
            total += (digit or 1) * unit
            digit = 0
        else:
            digit = digit * 10 + '零一二三四五六七八九'.index(ch)
    return total + digit if total + digit < 1000000 else None


def visible(node):
    if node.tag in ('nav', 'script', 'style'):
        return
    block = node.tag in ('p', 'div', 'br', 'h1', 'h2', 'h3', 'li', 'section')
    if block:
        yield '\n'
    yield node.text or ''
    for child in node:
        yield from visible(child)
        yield child.tail or ''
    if block:
        yield '\n'


def chapter(doc):
    body = doc.find('body')
    title = doc.findtext('head/title', '').strip()
    n = number(title)
    if n is None:
        heading = next((x for x in body.iter() if x.tag in ('h1', 'h2', 'h3')), None)
        if heading is not None:
            title = ''.join(heading.itertext()).strip()
            n = number(title)
    if n is None:
        return None
    # 忽略复用章题的标题行和空行，保留正文内的空格及标点。
    lines = (s.strip() for s in ''.join(visible(body)).splitlines())
    return n, title, '\n'.join(s for s in lines if s and s != title)


def missing(nums):
    gaps = []
    for a, b in zip(nums, nums[1:]):
        if b - a <= 10:
            gaps.extend(range(a + 1, b))
        else:
            gaps.append(f'{a+1}–{b-1}')
    return gaps


def audit(path, term=None, short=500):
    """只保留序号、计数和用于判重的内存摘要，不返回原文或摘要。"""
    positions, bodies = defaultdict(list), defaultdict(list)
    hits, brief = [], []
    count = 0
    if str(path).replace('\\', '/').startswith('//') or not Path(path).is_file():
        invalid()
    with zipfile.ZipFile(path, 'r') as book:
        for pos, doc in documents(book):
            parsed = chapter(doc)
            if not parsed:
                continue
            n, title, text = parsed
            count += 1
            positions[n].append((count, pos))
            if len(''.join(text.split())) < short:
                brief.append(n)
            if text:
                bodies[sha256(text.encode()).digest()].append(n)
            if term and (term in title or term in text):
                hits.append(n)
    if not count:
        invalid()
    repeats = {n: seq for n, seq in positions.items() if len(seq) > 1}
    return dict(count=count, distinct=len(positions), gaps=missing(sorted(positions)),
                absent=max(positions) - min(positions) + 1 - len(positions),
                repeats=repeats, short=brief, duplicates=[v for v in bodies.values() if len(v) > 1],
                hits=hits)


def listed(values):
    return '、'.join(map(str, values)) or '无'


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, '参数不正确，请使用 --help 查看用法。\n')


def main():
    parser = Parser(prog='book_audit.py', description=__doc__, allow_abbrev=False)
    parser.add_argument('epub', help='自有、未加密的本地 EPUB 文件')
    parser.add_argument('--term', help='在章题和正文中查找短地名，按原字匹配')
    parser.add_argument('--short', type=int, default=500, help='短章阈值，默认不足 500 个非空白字符')
    args = parser.parse_args()
    if args.term is not None:
        args.term = args.term.strip()
    if args.short < 1 or (args.term is not None and not 1 <= len(args.term) <= 24):
        parser.error('')
    try:
        result = audit(args.epub, args.term, args.short)
    except Exception:
        # ZIP、XML 等异常可能包含用户路径、书内文件名或文本，一概不回显。
        parser.exit(1, '无法核对。请检查本地文件是否为未加密且含有编号章节的标准 EPUB。\n')
    print(f"编号篇目 {result['count']} 篇，章号 {result['distinct']} 个")
    print('缺号', result['absent'], '个', listed(result['gaps']))
    print('重号', len(result['repeats']), '组（编号篇目顺序和 spine 顺序均从 1 起算）')
    for n, seq in result['repeats'].items():
        print(f'  第{n}章  篇序 {listed(a for a, b in seq)}  spine {listed(b for a, b in seq)}')
    print(f"短章 {len(result['short'])} 篇（不足 {args.short} 个非空白字符）", listed(result['short']))
    print('正文完全重复', len(result['duplicates']), '组', ' / '.join(map(listed, result['duplicates'])))
    if args.term:
        print('字面命中', len(result['hits']), '篇', listed(result['hits']))


if __name__ == '__main__':
    main()
