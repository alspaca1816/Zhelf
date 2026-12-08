import pytest

from app.normalization import normalize_doi, normalize_url


@pytest.mark.parametrize('value', ['10.1234/AbC(1).x;2', 'doi:10.1234/AbC(1).x;2', 'https://doi.org/10.1234/AbC(1).x;2', 'http://dx.doi.org/10.1234/AbC(1).x;2', ' DOI: 10.1234/AbC(1).x;2 '])
def test_doi_variants(value):
    assert normalize_doi(value) == '10.1234/abc(1).x;2'


@pytest.mark.parametrize('value', ['abc', '10.123/x', '10.1234/', '10.1234/a b', 'https://evil.org/10.1234/a', '11.1234/a', '10.1234/a\x7fb'])
def test_invalid_doi(value):
    with pytest.raises(ValueError):
        normalize_doi(value)


@pytest.mark.parametrize('value', ['HTTPS://Example.COM:443/Study/?utm_source=x&fbclid=y&gclid=z&id=42#section', 'https://example.com/Study?id=42'])
def test_url_equivalence(value):
    assert normalize_url(value) == 'https://example.com/Study?id=42'


def test_url_preserves_meaningful_parts():
    assert normalize_url('http://EXAMPLE.com:80/Case/Path/?q=One+Two&tag=a&tag=b&empty=&UTM_MEDIUM=x') == 'http://example.com/Case/Path?q=One+Two&tag=a&tag=b&empty='
    assert normalize_url('https://example.com/path') != normalize_url('https://example.com/Path')
    assert normalize_url('https://example.com:8443/') == 'https://example.com:8443'
    assert normalize_url('http://[::1]:80/#x') == 'http://[::1]'


@pytest.mark.parametrize('value', ['ftp://example.com', 'javascript:alert(1)', '//example.com', 'https://', 'https://a b.com/', 'https://example.com:99999', 'https://user:pass@example.com', 'https://example.com\\evil'])
def test_invalid_urls(value):
    with pytest.raises(ValueError):
        normalize_url(value)


def test_empty_identifiers():
    assert normalize_doi(' ') is None
    assert normalize_url(None) is None
