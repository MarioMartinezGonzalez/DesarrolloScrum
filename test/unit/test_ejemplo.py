import pytest


def test_suma_basica():
    assert 2 + 2 == 4


@pytest.mark.integration
def test_integracion_ejemplo():
    assert True
