# The post-processing of converter SVG output: the page size of
# pdftocairo's SVG in psimport (size_in_pt) and the inlining of use
# elements in the EPS vector export of svgsaver (inline_uses).

import xml.etree.ElementTree as ET

import pytest

import testsupport

SVG = '{http://www.w3.org/2000/svg}'
XLINK_HREF = '{http://www.w3.org/1999/xlink}href'


def helper(module, name):
    # the helpers are newer than the baseline build of --record
    testsupport.sketch()
    import importlib
    mod = importlib.import_module(module)
    if not hasattr(mod, name):
        pytest.skip('build without %s.%s' % (module, name))
    return getattr(mod, name)


def size_in_pt():
    return helper('Sketch.Plugins.Filters.Lib.psimport', 'size_in_pt')


def inline_uses():
    return helper('Sketch.Plugins.Filters.svgsaver', 'inline_uses')


def test_size_in_pt_unitless():
    data = (b'<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg"'
            b' width="300" height="200.5" viewBox="0 0 300 200.5">'
            b'<rect width="10" height="20"/></svg>')
    result = size_in_pt()(data)
    assert b'width="300pt" height="200.5pt" viewBox="0 0 300 200.5"' \
        in result
    # only the root element
    assert b'<rect width="10" height="20"/>' in result


def test_size_in_pt_keeps_units():
    data = b'<svg width="300pt" height="200pt" stroke-width="2">'
    assert size_in_pt()(data) == data


def test_size_in_pt_import():
    # the unitless size of older pdftocairo versions is pt
    testsupport.sketch()
    from Sketch.Plugins.Filters.Lib import svgimport
    data = size_in_pt()(b'<svg xmlns="http://www.w3.org/2000/svg" '
                        b'width="300" height="200" viewBox="0 0 300 200">'
                        b'<rect width="300" height="200"/></svg>')
    assert svgimport.import_svg(data).PageSize() == (300, 200)


GLYPHS = '''<svg xmlns="http://www.w3.org/2000/svg"
  xmlns:xlink="http://www.w3.org/1999/xlink">
<defs><g>
<symbol overflow="visible" id="glyph-0-0"><path d="M 0 0 L 5 5"/></symbol>
<symbol overflow="visible" id="glyph-0-1"><path d="M 1 1 L 2 2"/></symbol>
</g>
<path id="kept" d="M 0 0 L 1 1"/></defs>
<path id="visible" d="M 3 3 L 4 4"/>
<g fill="red">
<use xlink:href="#glyph-0-0" x="20" y="30"/>
<use xlink:href="#glyph-0-1" x="32" y="30" transform="scale(2)"/>
<use xlink:href="#glyph-0-0" x="44" y="30"/>
<use xlink:href="#visible"/>
<use xlink:href="#missing"/>
</g>
<rect fill="url(#kept)" width="1" height="1"/>
</svg>'''


def test_inline_uses():
    root = ET.fromstring(GLYPHS)
    inline_uses()(root)
    uses = list(root.iter(SVG + 'use'))
    # only the reference to nothing stays
    assert [use.get(XLINK_HREF) for use in uses] == ['#missing']
    groups = [g for g in root.iter(SVG + 'g') if g.get('transform')]
    assert [g.get('transform') for g in groups] == \
        ['translate(20,30)', 'scale(2) translate(32,30)', 'translate(44,30)']
    assert [p.get('d') for g in groups for p in g] == \
        ['M 0 0 L 5 5', 'M 1 1 L 2 2', 'M 0 0 L 5 5']
    ids = [elem.get('id') for elem in root.iter() if elem.get('id')]
    # the symbols are gone, the visible original and a still referenced
    # definition stay; the copies have no ids
    assert sorted(ids) == ['kept', 'visible']
    assert len(root.findall('.//%spath[@d="M 3 3 L 4 4"]' % SVG)) == 2
