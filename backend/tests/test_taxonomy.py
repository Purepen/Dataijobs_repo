import re

from dataijob.core import taxonomy as t


def test_exactly_ten_roles_six_seniority_levels_seven_regions():
    assert len(t.ROLES) == 10 and len(t.SENIORITY) == 6 and len(t.REGIONS) == 7


def test_keys_and_slugs_unique_and_url_safe():
    for terms in (t.ROLES, t.SENIORITY, t.REGIONS):
        keys, slugs = [x.key for x in terms], [x.slug for x in terms]
        assert len(set(keys)) == len(keys) and len(set(slugs)) == len(slugs)
        assert all(re.fullmatch(r"[a-z]+(-[a-z]+)*", s) for s in slugs)
        assert all(re.fullmatch(r"[a-z]+(_[a-z]+)*", k) for k in keys)


def test_role_slugs_do_not_collide_with_region_slugs():
    # landing pages combine them: /<role>-jobs/<region>
    assert not {x.slug for x in t.ROLES} & {x.slug for x in t.REGIONS}
