import pytest


@pytest.fixture(autouse=True)
def teams_with_the_technique_form(request):
    """Every test here that uses the club starts with the shooting technique form in both teams."""
    if "club" in request.fixturenames:
        request.getfixturevalue("technique_form")
