import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from blindspot.handler import serve
from scripts.dashboard import Archive


@unittest.skipUnless(Path("reports/examples.json").exists() and
                     Path("data/processed/reliability/episodes.json").exists() and
                     Path("data/processed/panel.csv.gz").exists(), "build the local evidence")
class ServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = Archive()
        cls.api = cls.archive.api
        cls.payload = {**cls.api.catalog["simulation"], "shared": True}

    def call(self, path, body=None, **query):
        event = {"rawPath": path, "queryStringParameters": query,
                 "requestContext":{"http":{"method":"GET" if body is None else "POST"}},
                 "body":body if isinstance(body,str) else json.dumps(body)}
        response = serve(event,lambda:self.api)
        return response["statusCode"],json.loads(response["body"])

    def test_replay_route(self):
        status, result = self.call("/episodes", replay="alipur")
        self.assertEqual(status, 200)
        self.assertEqual(result["threshold"], 12)
        self.assertEqual(result["frames"][21]["event"], "opened")
        self.assertNotIn("streams", self.api.catalog)
        self.assertEqual(self.call("/episodes", replay="unknown")[0], 404)

    def test_all_episode_means(self):
        _, summaries = self.call("/episodes")
        self.assertEqual(len(summaries),19)
        for i, item in enumerate(summaries):
            self.assertNotIn("channels",item)
            for row in self.archive.catalog["episodes"][i]["full_hours"]:
                status, result = self.call("/episodes/"+item["id"],hour=row["hour"])
                self.assertEqual(status,200)
                self.assertEqual(len(result["full_hours"]),1)
                for metric in ("observed_mean","excluded_mean","exclusion_delta"):
                    self.assertAlmostEqual(result["full_hours"][0][metric],row[metric])

    def test_invalid(self):
        self.assertEqual(self.call("/episodes/999")[0],404)
        self.assertEqual(self.call("/episodes/0",hour="unknown")[0],400)
        self.assertEqual(self.call("/simulate","x"*4097)[0],413)
        self.assertEqual(self.call("/simulate","{")[0],400)
        site = self.payload["hidden"][0]
        for changes in [dict(hidden=x) for x in ([],None,"bad",["invalid"],[{}],
                         [site,site],list(self.api.catalog["names"])[:21])] + [
                         dict(shared="true"),dict(start="bad"),dict(end=self.payload["start"])]:
            self.assertEqual(self.call("/simulate",{**self.payload,**changes})[0],400)

    def test_concurrent_masks_are_isolated(self):
        query = dict(start=self.payload["start"],end=self.payload["end"],mode="control")
        original = self.call("/audit",**query)[1]

        def simulate(i):
            hidden = self.payload["hidden"][:1+i%7]
            status, result = self.call("/simulate",{**self.payload,"hidden":hidden})
            self.assertEqual(status,200)
            self.assertEqual(result["original_id"],original["result_id"])
            self.assertEqual(result["hidden"],sorted(hidden))
            self.assertEqual(result["counts"][1],original["counts"][1]-len(hidden))
            return result["result_id"]

        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(len(set(pool.map(simulate,range(56)))),7)
        self.assertEqual(self.call("/audit",**query)[1],original)
        masked = self.call("/simulate",self.payload)[1]
        self.assertAlmostEqual(masked["observed"],self.archive.sim["masked"]["observed"])
