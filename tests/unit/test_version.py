import pydata_google_auth
from pydata_google_auth import version


def test_version():
    assert isinstance(pydata_google_auth.__version__, str)
    assert pydata_google_auth.__version__
    assert pydata_google_auth.__version__ == version.__version__
