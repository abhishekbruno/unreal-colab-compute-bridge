import unittest

from uccb.residency_report import summarize


class ResidencyTests(unittest.TestCase):
    def test_extracts_only_fixture_assets_and_keeps_missing_unavailable(self):
        row = ("4096,4096,10923,0,1024,1024,683,PF_DXT1,World,"
               "/Game/UCCBResidency/UCCBResidency00.UCCBResidency00,YES,NO,NO,22,13,NO")
        result = summarize([
            "LogPython: UCCB resource diagnostic start: baseline",
            "[10]LogEngine: " + row,
            "[11]LogEngine: " + row.replace("/Game/UCCBResidency/", "/Engine/"),
            "LogPython: UCCB resource diagnostic end: baseline",
            "LogPython: UCCB resource diagnostic start: restored",
            "LogPython: UCCB resource diagnostic end: restored",
        ])
        self.assertEqual(result["baseline"]["resident_kib"], 683)
        self.assertEqual(result["baseline"]["textures"][0]["resident_size"], [1024, 1024])
        self.assertIsNone(result["restored"]["resident_kib"])
