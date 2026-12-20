import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys
import types
import pandas as pd
from reversal import detect_reversal

def bars(last, previous=None, n=120):
    rows = [(100,101,99,100,1000)]*n
    if previous:
        rows[-2] = previous
    rows[-1] = last
    return pd.DataFrame(rows, columns=["open","high","low","close","volume"],
                        index=pd.bdate_range("2025-01-01",periods=n))

def mirror(d):
    x = d.copy()
    x["open"] = 200-d.open
    x["close"] = 200-d.close
    x["high"] = 200-d.low
    x["low"] = 200-d.high
    return x

class ReversalTests(unittest.TestCase):
    def test_pin(self):
        d = bars((99.4,100.1,94,100,1000), (100,101,98,99,1000))
        for frame, direction in ((d,"LONG"),(mirror(d),"SHORT")):
            result = detect_reversal(frame,"TEST")
            self.assertEqual(result["Segnale"],direction)
            self.assertIn("Pin Bar",result["Pattern"])
            self.assertEqual(result["Contatto banda"],"Attuale")

    def test_engulf_previous(self):
        d = bars((98.8,100.5,98.8,100.3,1000),(100,100.4,94,99,1000))
        d.iloc[:-2, d.columns.get_loc("close")] = [99 if i%2 else 101 for i in range(len(d)-2)]
        for frame,direction in ((d,"LONG"),(mirror(d),"SHORT")):
            result = detect_reversal(frame,"TEST")
            self.assertEqual(result["Segnale"], direction)
            self.assertEqual(result["Pattern"],"Engulfing")
            self.assertEqual(result["Contatto banda"],"Precedente")

    def test_outside_and_no_touch(self):
        d=bars((96,96.2,90,96.1,1000),(100,101,98,99,1000))
        self.assertIsNone(detect_reversal(d,"TEST"))
        self.assertIsNone(detect_reversal(bars((100,101,99,100,1000)),"TEST"))
        d=bars((100,100.1,99.9,100.05,1000),(100,101,98,99,1000))
        self.assertIsNone(detect_reversal(d,"TEST"))

    def test_scanner_combined_and_cutoff(self):
        if "yfinance" not in sys.modules:
            sys.modules["yfinance"] = types.SimpleNamespace(download=lambda *a,**kw: None)
        import scanner
        d=bars((99.4,100.1,94,100,1000),(100,101,98,99,1000))
        cutoff=d.index[-1].date()
        d2=pd.concat([d,pd.DataFrame([(150,151,149,150,1000)],columns=d.columns,index=[d.index[-1]+pd.Timedelta(days=1)])])
        data=d2.rename(columns=str.title)
        data.columns=pd.MultiIndex.from_product([data.columns,["TEST"]])
        with patch.object(scanner.yf,"download",return_value=data):
            ema, rev = scanner.scan_symbol("TEST",cutoff)
        self.assertEqual(ema["Segnale"],"CROSS UP")
        self.assertEqual(rev["Segnale"],"LONG")
        self.assertEqual(rev["Data"],str(cutoff))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"history.csv"
            df=pd.DataFrame([ema])
            self.assertEqual(scanner.update_history(df,p),(1,1))
            self.assertEqual(scanner.update_history(df,p),(0,1))

if __name__=="__main__":
    unittest.main()
