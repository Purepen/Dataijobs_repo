"""Curated list parsing (PLAN 7.3) on lines copied from the pinned READMEs (2026-12-17)."""
from dataijob.discovery.lists import parse

SAMPLE = """**[See them on a world map, with filters](https://gmberton.github.io/awesome-machine-learning-startups/)**
|[Synapse Analytics](https://synapse-analytics.io)|[Link](https://linkedin.com/company/synapse-analytics)|2018|82|47k|Software Development|
|[G42](https://www.g42.ai)|[Link](https://linkedin.com/company/g42ai)|N/A|6.2k|339k|IT Services and IT Consulting|
- [NLX](https://nlx.ai) - We transform customer contact into personalized self-service experiences.
Fundraised around $14.6MM according to [DealRoom](https://app.dealroom.co/companies/nlx_1)
[10up](https://10up.com/)                         | Web consulting                           | WordPress, PHP, Node, Web, React               | ✗
Missing a startup? [Open an issue](https://github.com/gmberton/awesome-machine-learning-startups/issues/new) with its LinkedIn page.
|[G42 again](https://g42.ai/about)|[Link](https://linkedin.com/company/g42ai)|"""


def test_parse_real_lines():
    assert parse(SAMPLE) == [("Synapse Analytics", "https://synapse-analytics.io"), ("G42", "https://www.g42.ai"),
                             ("NLX", "https://nlx.ai"), ("10up", "https://10up.com/")]
