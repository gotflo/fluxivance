import unittest
from scripts.audit_sources import inspect_payload, probe
from pathlib import Path

class AuditPayloadTests(unittest.TestCase):
    def test_json(self):
        r=inspect_payload(b'{"schemaVersion":"1.0","hospitals":[]}', 'json', ['hospitals'])
        self.assertEqual(r['hospitals_count'],0)
    def test_html_rejected(self):
        with self.assertRaises(ValueError):
            inspect_payload(b'<!DOCTYPE html><html>error</html>', 'csv')
    def test_csv(self):
        r=inspect_payload(b'id,value\n1,2\n2,3\n', 'csv', ['id'])
        self.assertEqual(r['rows'],2)
        self.assertEqual(r['columns'],['id','value'])
    def test_missing_keys(self):
        with self.assertRaises(ValueError):
            inspect_payload(b'{"other":1}', 'json', ['hospitals'])
    def test_bad_csv(self):
        with self.assertRaises((ValueError, __import__('csv').Error)):
            inspect_payload(b'a,b\n1,2\n3,4,5\n', 'csv')
    def test_catalog_not_fetched(self):
        r=probe({'id':'example','url':'https://example.com','format':'catalog'},Path('.'),1,1024)
        self.assertEqual(r['status'],'catalog_only')
        self.assertFalse(r['enabled'])
        self.assertEqual(r['qualification_status'],'pending')
    def test_non_https_rejected(self):
        r=probe({'id':'example','url':'http://example.com','format':'json'},Path('.'),1,1024)
        self.assertEqual(r['status'],'failed')
        self.assertFalse(r['enabled'])

if __name__=='__main__': unittest.main()
