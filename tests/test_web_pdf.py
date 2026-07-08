from adapters.web_pdf import DEFAULT_SELECTOR, parse_links

HTML = """
<html><body>
  <a href="/docs/carta-231.pdf">Carta Dynamo 231</a>
  <a href="https://cdn.example.com/carta-230.pdf"></a>
  <a href="/docs/carta-231.pdf">Carta Dynamo 231 (duplicate)</a>
  <a href="/about">About us</a>
  <a>no href</a>
</body></html>
"""


def test_parse_links_default_selector():
    links = parse_links(HTML, "https://fund.com.br/cartas", DEFAULT_SELECTOR)
    assert links == [
        ("Carta Dynamo 231", "https://fund.com.br/docs/carta-231.pdf"),
        ("carta-230.pdf", "https://cdn.example.com/carta-230.pdf"),  # title falls back to filename
    ]


def test_parse_links_custom_selector():
    links = parse_links(HTML, "https://fund.com.br/", "a[href='/about']")
    assert links == [("About us", "https://fund.com.br/about")]
