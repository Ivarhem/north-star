import unittest
from pathlib import Path
from unittest.mock import patch
from terminal import acquisition,service,query,analysis_store
from terminal.producer import produce
from tests_terminal.fixtures import NOW
from tests_terminal.support import temporary

RSS=b'''<rss version="2.0"><channel><title>Synthetic</title><item><title>Synthetic supply</title><link>https://example.invalid/article</link><description>Supply plan announced.</description><pubDate>Wed, 09 Sep 2026 03:00:00 GMT</pubDate></item></channel></rss>'''

class Acquisition(unittest.TestCase):
    def setUp(self):
        self.tmp=temporary();self.addCleanup(self.tmp.cleanup)
        self.a,self.r=[Path(self.tmp.name)/name for name in ("analysis.sqlite","read.sqlite")]
        service.initialize(self.a,self.r)
        self.manifest={"schema":"pt.acquisition.v1","synthetic":True,"feeds":["https://example.invalid/feed","https://example.invalid/feed"]}

    def test_default_feed_adapter_producer_store_query_and_conditional_reuse(self):
        requests=[]
        def fetcher(url,headers):
            requests.append((url,headers))
            return {"status":200,"body":RSS,"etag":"synthetic-etag"} if len(requests)==1 else {"status":304,"body":b""}
        with patch("urllib.request.urlopen",side_effect=AssertionError("offline only")):
            bundle=acquisition.collect(self.a,self.manifest,"collection-1",fetcher=fetcher,clock=lambda:NOW)
            service.cycle(self.a,self.r,produce(bundle),as_of=NOW,isolated=True)
            first=query.scope(self.r,"issues",NOW)["records"][0]
            later="2026-09-09T05:00:00Z"
            bundle=acquisition.collect(self.a,self.manifest,"collection-2",fetcher=fetcher,clock=lambda:later)
            service.cycle(self.a,self.r,produce(bundle),as_of=later,isolated=True)
            second=query.scope(self.r,"issues",later)["records"][0]
        self.assertEqual(len(requests),2)  # duplicate URL never fetched twice per cycle
        self.assertEqual(requests[1][1]["If-None-Match"],"synthetic-etag")
        self.assertEqual(first["analysis_id"],second["analysis_id"])
        self.assertEqual(first["analysis_completed_at"],second["analysis_completed_at"])
        self.assertEqual(second["sources"][0]["collected_at"],NOW)
        self.assertEqual(second["sources"][0]["published_at"],"2026-09-09T03:00:00+00:00")
        self.assertEqual(second["publication_run_id"],"collection-2")

    def test_feed_failure_preserves_last_good_and_is_not_zero(self):
        bundle=acquisition.collect(self.a,self.manifest,"good",fetcher=lambda *_:{"status":200,"body":RSS},clock=lambda:NOW)
        result=service.cycle(self.a,self.r,produce(bundle),as_of=NOW,isolated=True)
        def failure(*_):raise OSError("synthetic network failure")
        bundle=acquisition.collect(self.a,self.manifest,"failed",fetcher=failure,clock=lambda:NOW)
        service.cycle(self.a,self.r,produce(bundle),as_of=NOW,isolated=True)
        group=query.scope(self.r,"issues",NOW)
        self.assertEqual(group["state"],"last_good")
        self.assertEqual(group["last_attempt"]["outcome"],"failed")
        self.assertEqual(group["last_attempt"]["input_reasons"][0]["reason"],"collection_failed")

    def test_atom_updated_is_not_publication_and_unknown_feed_is_not_empty_success(self):
        atom=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Unknown publication</title><updated>2026-09-09T03:00:00Z</updated></entry></feed>'
        bundle=acquisition.collect(self.a,self.manifest,"unknown-time",fetcher=lambda *_:{"status":200,"body":atom},clock=lambda:NOW)
        self.assertIsNone(bundle["sources"][0]["published_at"])
        service.cycle(self.a,self.r,produce(bundle),as_of=NOW,isolated=True)
        self.assertEqual(query.scope(self.r,"issues",NOW)["last_attempt"]["outcome"],"excluded")
        bad=acquisition.collect(self.a,self.manifest,"bad-format",fetcher=lambda *_:{"status":200,"body":b'<unknown/>'},clock=lambda:NOW)
        self.assertEqual(bad["scopes"]["issues"],"failed")
        self.assertIsNone(acquisition.published("2026-09-09T03:00:00"))

if __name__=="__main__":unittest.main()
