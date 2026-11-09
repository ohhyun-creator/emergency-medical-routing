import unittest
from datetime import datetime, timezone
from unittest.mock import Mock

from regional_medical_api import MedicalApiClient, MedicalApiError


REGION = {"stage1": "서울특별시", "stage2": "강남구"}
NOW = datetime(2026, 11, 5, 3, tzinfo=timezone.utc)


def xml(item, total=1, code="00", namespace=False, page=1):
    ns = ' xmlns="urn:test"' if namespace else ""
    return f"<response{ns}><header><resultCode>{code}</resultCode></header><body><items>{item}</items><pageNo>{page}</pageNo><totalCount>{total}</totalCount></body></response>".encode()


class RegionalClientTests(unittest.TestCase):
    def test_both_endpoints_region_pagination_namespace_and_raw_preservation(self):
        transport = Mock(side_effect=[xml("<item><hpid>A1</hpid><hvec> 0 </hvec><hvidate>20261105120000</hvidate></item>", 2, namespace=True),
                                      xml("<item><hpid>A2</hpid></item>", 2, page=2),
                                      xml("<item><hpid>A1</hpid><MKioskTy1>Y</MKioskTy1></item>")])
        client = MedicalApiClient("local-test-placeholder", transport=transport, page_size=1, clock=lambda: NOW, severe_sm_type=1)
        resources = client.fetch_resources(REGION)
        severe = client.fetch_severe(REGION)
        self.assertEqual([x["hpid"] for x in resources], ["A1", "A2"])
        self.assertEqual(resources[0]["hvec"], " 0 ")
        self.assertEqual(resources[0]["hvidate"], "20261105120000")
        self.assertEqual(resources[0]["_fetched_at_utc"], NOW.isoformat())
        self.assertEqual(severe[0]["MKioskTy1"], "Y")
        self.assertEqual(transport.call_args_list[2].args[1]["SM_TYPE"], 1)
        self.assertTrue(transport.call_args_list[0].args[0].endswith("getEmrrmRltmUsefulSckbdInfoInqire"))
        self.assertTrue(transport.call_args_list[2].args[0].endswith("getSrsillDissAceptncPosblInfoInqire"))
        self.assertEqual([call.args[1]["pageNo"] for call in transport.call_args_list], [1, 2, 1])
        self.assertTrue(all(call.args[1]["STAGE2"] == "강남구" for call in transport.call_args_list))

    def test_failures_are_safe_and_partial_pages_not_silent(self):
        for payload, reason in [(b"bad XML", "invalid_xml"), (xml("", code="22"), "api_error"),
                                (b"<response/>", "invalid_response"),
                                (xml("", total=2), "incomplete_response")]:
            with self.subTest(reason=reason):
                client = MedicalApiClient("local-test-placeholder", transport=Mock(return_value=payload))
                with self.assertRaises(MedicalApiError) as caught:
                    client.fetch_resources(REGION)
                self.assertEqual(caught.exception.code, reason)
        transport = Mock(side_effect=[xml("<item><hpid>A1</hpid></item>", 2), RuntimeError("secret-in-url")])
        client = MedicalApiClient("local-test-placeholder", transport=transport, page_size=1)
        with self.assertRaises(MedicalApiError) as caught:
            client.fetch_resources(REGION)
        self.assertEqual(str(caught.exception), "transport_error")
        self.assertNotIn("secret", str(caught.exception))
        self.assertEqual(caught.exception.partial_records[0]["hpid"], "A1")

    def test_page_limit_missing_credentials_and_region_validation(self):
        with self.assertRaises(MedicalApiError) as caught:
            MedicalApiClient("")
        self.assertEqual(caught.exception.code, "missing_credentials")
        client = MedicalApiClient("local-test-placeholder", transport=Mock(return_value=xml("<item><hpid>A1</hpid></item>", 2)), page_size=1, max_pages=1, severe_sm_type=1)
        with self.assertRaises(MedicalApiError) as caught:
            client.fetch_severe(REGION)
        self.assertEqual(caught.exception.code, "page_limit")
        with self.assertRaises(ValueError):
            client.fetch_resources({"stage1": "", "stage2": "강남구"})

    def test_missing_total_count_is_not_a_complete_success(self):
        payload = b"<response><header><resultCode>00</resultCode></header><body><items><item><hpid>A1</hpid></item></items><pageNo>1</pageNo></body></response>"
        client = MedicalApiClient("local-test-placeholder", transport=Mock(return_value=payload))
        with self.assertRaises(MedicalApiError) as caught:
            client.fetch_resources(REGION)
        self.assertEqual(caught.exception.code, "missing_total_count")

    def test_missing_page_number_and_duplicate_xml_fields_fail_safely(self):
        payload = b"<response><header><resultCode>00</resultCode></header><body><items/><totalCount>0</totalCount></body></response>"
        client = MedicalApiClient("local-test-placeholder", transport=Mock(return_value=payload))
        with self.assertRaises(MedicalApiError) as caught:
            client.fetch_resources(REGION)
        self.assertEqual(caught.exception.code, "missing_page_number")

    def test_duplicate_xml_fields_preserve_conflicts_without_selecting_value(self):
        payload = xml("<item><hpid>B</hpid><hpid>A</hpid><hvec>0</hvec><hvec>4</hvec></item>")
        client = MedicalApiClient("local-test-placeholder", transport=Mock(return_value=payload))
        with self.assertRaises(MedicalApiError) as caught:
            client.fetch_resources(REGION)
        self.assertEqual(caught.exception.code, "duplicate_xml_fields")
        self.assertEqual(caught.exception.partial_records[0]["_xml_fields"], [
            {"name": "hpid", "raw": "B"}, {"name": "hpid", "raw": "A"},
            {"name": "hvec", "raw": "0"}, {"name": "hvec", "raw": "4"}])


if __name__ == "__main__":
    unittest.main()
