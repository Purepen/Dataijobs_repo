"""PLAN 11.7: logo extraction rules (strings copied from live boards, 2026-12-18) and image checks. No network."""
import io

import pytest
from PIL import Image

from dataijob.discovery.logos import board_logo_url, site_icon_url, to_png


@pytest.mark.parametrize("ats, page, want", [
    ("greenhouse", '<meta property="og:image" content="https://s8-recruiting.cdn.greenhouse.io/external_greenhouse_job_boards/logos/400/040/300/original/a.png">',
     "https://s8-recruiting.cdn.greenhouse.io/external_greenhouse_job_boards/logos/400/040/300/original/a.png"),
    ("greenhouse", '<meta property="og:image" content="https://www.databricks.com/sites/default/files/careers-og.png">', None),
    ("ashby", '"logoWordmarkImageUrl":"https://app.ashbyhq.com/api/images/org-theme-wordmark/1/2","logoSquareImageUrl":"https://app.ashbyhq.com/api/images/org-theme-logo/1/2"',
     "https://app.ashbyhq.com/api/images/org-theme-logo/1/2"),
    ("ashby", '<link rel="icon" href="https://cdn.ashbyprd.com/cdn_assets/x/favicon.png">', None),       # Ashby's own icon
    ("lever", '<meta property="og:image" content="https://lever-client-logos.s3-us-west-2.amazonaws.com/b8-1.png">',
     "https://lever-client-logos.s3-us-west-2.amazonaws.com/b8-1.png"),
    ("smartrecruiters", '<meta property="og:image" content="https://c.smartrecruiters.com/sr-company-logo-prod/57a1/150px">',
     "https://c.smartrecruiters.com/sr-company-logo-prod/57a1/150px"),
    ("smartrecruiters", '<link rel="icon" href="https://av-www.smartrecruiters.com/sr-logo/1.0.22/winston/favicon.svg">', None),
    ("workable", '<link rel="icon" href="https://d2y4rc9q318ytb.cloudfront.net/accounts/940c/192x192/16-91a6.png">',
     "https://d2y4rc9q318ytb.cloudfront.net/accounts/940c/192x192/16-91a6.png"),
    ("workable", '<link rel="icon" href="https://workable-application-form.s3.amazonaws.com/static/favicon-96x96.png">', None),
    ("personio", '<img class="logo" src="https://assets.cdn.personio.de/logos/73262/social/00c8.jpg">',
     "https://assets.cdn.personio.de/logos/73262/social/00c8.jpg"),
    ("teamtailor", '<link rel="apple-touch-icon" href="https://images.teamtailor-cdn.com/images/s3/teamtailor-production/favicon_apple-v3/image_uploads/dfa6.png">',
     "https://images.teamtailor-cdn.com/images/s3/teamtailor-production/favicon_apple-v3/image_uploads/dfa6.png"),
    ("recruitee", "<html>anything</html>", None),
])
def test_only_company_specific_logo_paths_are_accepted(ats, page, want):
    assert board_logo_url(ats, page) == want


def test_site_icon_is_made_absolute():
    page = '<link rel="apple-touch-icon" sizes="180x180" href="/static/touch.png">'
    assert site_icon_url("https://acme.ai/", page) == "https://acme.ai/static/touch.png"
    assert site_icon_url("https://acme.ai/", "<link rel=\"icon\" href=\"/f.ico\">") is None


def _img(w, h, fmt="PNG"):
    b = io.BytesIO()
    Image.new("RGB", (w, h), (10, 107, 114)).save(b, fmt)
    return b.getvalue()


def test_logo_is_shrunk_to_a_small_png():
    png, w, h = to_png(_img(400, 400, "JPEG"))
    assert (w, h) == (128, 128) and png[:8] == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize("raw", [_img(1200, 300), _img(10, 10), _img(300, 1200), b"<svg xmlns='http://www.w3.org/2000/svg'/>"])
def test_banners_tiny_images_and_svg_are_rejected(raw):
    with pytest.raises(Exception):
        to_png(raw)


def test_wordmark_logos_are_kept():
    png, w, h = to_png(_img(561, 183))
    assert w == 128 and 40 <= h <= 43


def test_a_blocked_board_page_is_an_error_to_retry_not_no_logo():
    from dataijob.discovery.logos import find_logo

    class Resp:
        status_code, text, url = 403, "<html>blocked</html>", "https://job-boards.greenhouse.io/acme"

    class S:
        def get(self, *a, **k):
            return Resp()
    row = find_logo(S(), {"ats": "greenhouse", "slug": "acme", "website": None})
    assert row["status"] == "error" and "403" in row["error"]


def test_board_redirected_to_the_company_site_uses_that_sites_touch_icon():
    from dataijob.discovery import logos

    class Resp:
        status_code, url = 200, "https://careers.acme.com/"
        text = '<link rel="apple-touch-icon" href="/icons/touch.png">'

    class S:
        def get(self, *a, **k):
            return Resp()
    seen = {}
    def fake_download(s, url):
        seen["url"] = url
        return _img(180, 180)
    import pytest as _p
    mp = _p.MonkeyPatch()
    mp.setattr(logos, "_download", fake_download)
    try:
        row = logos.find_logo(S(), {"ats": "greenhouse", "slug": "acme", "website": None})
    finally:
        mp.undo()
    assert row["status"] == "ok" and row["source"] == "site_icon" and seen["url"] == "https://careers.acme.com/icons/touch.png"
