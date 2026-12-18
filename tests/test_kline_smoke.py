import ast
import asyncio
import pathlib
import struct
import unittest
import zlib

SOURCE = pathlib.Path("bot.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)

def load_functions(*names, namespace=None):
    namespace = {} if namespace is None else namespace
    nodes = [node for node in TREE.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names]
    found = {node.name for node in nodes}
    missing = set(names) - found
    if missing:
        raise AssertionError(f"Missing functions in bot.py: {sorted(missing)}")
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(module, "bot.py", "exec"), namespace)
    return namespace

class KlineSmokeTests(unittest.TestCase):
    def test_ohlc_aggregation_uses_real_samples(self):
        ns = load_functions("make_candles")
        history = [
            {"t": 120, "p": 0.42},
            {"t": 10, "p": 0.40},
            {"t": 55, "p": 0.47},
            {"t": 180, "p": 0.38},
            {"t": 999, "p": 1.20},
        ]
        candles = ns["make_candles"](history, "1h")
        self.assertEqual(len(candles), 2)
        self.assertEqual(candles[0], (0, 0.40, 0.47, 0.40, 0.42))
        self.assertEqual(candles[1], (180, 0.38, 0.38, 0.38, 0.38))

    def test_png_is_valid_and_has_expected_dimensions(self):
        ns = load_functions("png_chunk", "draw_kline_png")
        candles = [(0, 0.40, 0.48, 0.39, 0.46), (60, 0.46, 0.49, 0.41, 0.43)]
        png = ns["draw_kline_png"](candles)
        self.assertTrue(png.startswith(bytes([137]) + b"PNG" + bytes([13, 10, 26, 10])))
        self.assertEqual(struct.unpack(">II", png[16:24]), (720, 420))
        pos = 8
        idat = b""
        while pos < len(png):
            size = struct.unpack(">I", png[pos:pos+4])[0]
            kind = png[pos+4:pos+8]
            data = png[pos+8:pos+8+size]
            crc = struct.unpack(">I", png[pos+8+size:pos+12+size])[0]
            self.assertEqual(zlib.crc32(kind + data) & 0xffffffff, crc)
            if kind == b"IDAT":
                idat += data
            pos += 12 + size
            if kind == b"IEND":
                break
        decoded = zlib.decompress(idat)
        self.assertEqual(len(decoded), 420 * (1 + 720 * 3))

    def test_v2_history_request_and_pagination(self):
        calls = []
        async def fake_get(url, params):
            calls.append((url, dict(params)))
            if "cursor" not in params:
                return {
                    "data": [{"timestamp": 60, "price": 0.45, "resolution_seconds": 60}],
                    "pagination": {"has_more": True, "next_cursor": "next-page"},
                }
            return {
                "data": [{"timestamp": 120, "price": 0.48, "resolution_seconds": 60}],
                "pagination": {"has_more": False, "next_cursor": None},
            }
        ns = load_functions("make_candles", "get_kline_history", namespace={"get": fake_get})
        candles = asyncio.run(ns["get_kline_history"]("sample-token", "6h"))
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][0], "https://data-api.polymarket.com/v2/prices-history")
        self.assertEqual(calls[0][1], {"token_id": "sample-token", "interval": "6h", "bucket_seconds": 300})
        self.assertEqual(calls[1][1]["cursor"], "next-page")
        self.assertEqual(candles[0][1:], (0.45, 0.48, 0.45, 0.48))

if __name__ == "__main__":
    unittest.main()
