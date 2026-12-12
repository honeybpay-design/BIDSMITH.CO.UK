from decimal import Decimal
import pytest
import simplejson
from pipelines.fts import BASE, normalize
from pipelines.sync import validate_url


def test_large_source_amount_retains_precision():
    release = {'ocid': 'test', 'id': 'release', 'date': '2025-01-01T00:00:00Z',
               'amount': Decimal('1e400')}
    row = normalize({'releases': [release]}, dumps=simplejson.dumps)[0]
    assert row['raw']['amount'].is_finite()
    assert len(row['sha256']) == 64


@pytest.mark.parametrize('bad', ['http://www.find-tender.service.gov.uk',
                                 BASE.replace('.uk/', '.uk.example/'), BASE + '/other'])
def test_untrusted_pagination_rejected(bad):
    with pytest.raises(ValueError):
        validate_url(bad)
