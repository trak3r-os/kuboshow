import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from model import _default_output
from output_gl import OutputPass


class OutputCropTest(unittest.TestCase):
    def setUp(self):
        self.gl = Mock()
        self.output = OutputPass.__new__(OutputPass)
        self.output._gl = self.gl
        self.output._width, self.output._height = 640, 360
        self.output._vao = 1
        self.output._text_last = ""
        self.output._text_tex_id = 2
        self.output._text_size = (512, 32)
        self.result = SimpleNamespace(tex_a=3, tex_b=4, mix=0, blend=0)

    def uploaded_crop(self, **snapshot):
        self.gl.glUniform4f.reset_mock()
        with patch.object(self.output, "_output_pass", return_value=(123, {}, None)), \
             patch.object(self.output, "_loc", side_effect=lambda name: name):
            self.output.draw(snapshot, self.result, 0, 0, 0)
        uploads = [call.args[1:] for call in self.gl.glUniform4f.call_args_list
                   if call.args[0] == "outCrop"]
        self.assertEqual(len(uploads), 1)
        return uploads[0]

    def assertCropAlmostEqual(self, actual, expected):
        for got, want in zip(actual, expected):
            self.assertAlmostEqual(got, want)

    def test_defaults_and_no_output_reset(self):
        out = _default_output()
        self.assertCropAlmostEqual(self.uploaded_crop(outputs=[out], left=.2), (.2, 0, 0, 0))
        self.assertCropAlmostEqual(self.uploaded_crop(), (0, 0, 0, 0))
        self.assertCropAlmostEqual(self.uploaded_crop(outputs=[out]), (0, 0, 0, 0))

    def test_nested_screen_crop_then_margins_then_horizontal_interval(self):
        out = dict(_default_output(), crop={"l": .1, "r": .2, "t": .1, "b": .05})
        actual = self.uploaded_crop(outputs=[out], left=.1, right=.2, top=.3,
                                    bottom=.1, cropStart=.2, cropEnd=.9)
        self.assertCropAlmostEqual(actual, (.268, .389, .355, .135))
        self.assertEqual(out["crop"], {"l": .1, "r": .2, "t": .1, "b": .05})

    def test_no_outputs_still_apply_global_crop(self):
        self.assertCropAlmostEqual(self.uploaded_crop(cropStart=.1, cropEnd=.3, top=.4),
                                   (.1, .7, .4, 0))

    def test_empty_or_inverted_range_uploads_nonpositive_width(self):
        for start, end in ((.8, .2), (.5, .5)):
            with self.subTest(start=start, end=end):
                left, right, _, _ = self.uploaded_crop(outputs=[_default_output()],
                                                       cropStart=start, cropEnd=end)
                self.assertGreaterEqual(left + right, 1)
