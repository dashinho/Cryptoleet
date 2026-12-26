import pytest

from generator.package import MalformedPackage, parse_package
from generator.tests.fakes import PROGRAMS, package


def test_a_good_package_is_cleaned_up():
    p = parse_package(package(title="  Sum  ", tags=[" DP ", "Greedy"], estimatedDifficulty=1500.0))
    assert (p.title, p.tags, p.estimated_difficulty) == ("Sum", ["dp", "greedy"], 1500)
    assert p.programs.brute_force == PROGRAMS["bruteForce"]
    assert p.samples[0].input == "3\n1 2 3\n", "samples are kept exactly"


@pytest.mark.parametrize(
    "changes, where",
    [
        ({"title": "x"}, "title"),
        ({"title": None}, "title"),
        ({"statementMd": "x" * 60 + "<Script>alert(1)</script>"}, "raw HTML"),
        ({"statementMd": "x" * 60 + "< iframe src=x>"}, "raw HTML"),
        ({"tags": []}, "tags"),
        ({"tags": ["  "]}, "tags.0"),
        ({"estimatedDifficulty": 700}, "estimatedDifficulty"),
        ({"estimatedDifficulty": 1500.5}, "estimatedDifficulty"),
        ({"estimatedDifficulty": "1500"}, "estimatedDifficulty"),
        ({"samples": [{"input": "1", "output": "1"}]}, "samples"),
        ({"testSizes": {"small": 51, "medium": 100, "large": 1000}}, "testSizes.small"),
        ({"testSizes": {"small": 10, "medium": 5, "large": 1000}}, "small <= medium <= large"),
        ({"programs": PROGRAMS | {"validator": ""}}, "programs.validator"),
        ({"programs": PROGRAMS | {"reference": "é" * 33_000}}, "over 65536 bytes"),
    ],
)
def test_bad_packages_say_what_is_wrong(changes, where):
    with pytest.raises(MalformedPackage, match=where):
        parse_package(package(**changes))


@pytest.mark.parametrize("raw", [None, [], "text", {}])
def test_other_json_is_refused(raw):
    with pytest.raises(MalformedPackage):
        parse_package(raw)
