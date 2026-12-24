import unittest
from layout import Composer, Detector, EN, RU, TO_EN, TO_RU


class TestComposition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.detector = Detector()

    def setUp(self):
        self.w = Composer(self.detector)

    def type(self, keys):
        for ch in keys:
            self.w.add(ch)
        return self.w.text

    def write(self, text):
        output = []
        for word in text.split():
            self.type(word)
            output.append(self.w.finish())
        return " ".join(output)

    def test_midword(self):
        self.assertEqual(self.type("ghbd"), "прив")
        self.assertEqual(self.type("tn"), "привет")
        self.assertEqual(self.w.finish(), "привет")
        self.assertEqual(self.type("r"), "к")

    def test_reverse(self):
        self.w.toggle()
        self.assertEqual(self.type("hell"), "hell")
        self.assertEqual(self.type("o"), "hello")
        self.w.finish()
        self.assertEqual(self.w.language, EN)

    def test_case(self):
        self.assertEqual(self.write("Ghbdtn Vbh HELLO WORLD"), "Привет Мир HELLO WORLD")

    def test_two_layouts(self):
        self.assertEqual(
            self.write("ghbdtn rfr ltkf hello world ghjdthrf"),
            "привет как дела hello world проверка",
        )

    def test_short(self):
        self.assertEqual(self.write("rfr lf no"), "как да no")

    def test_special_keys(self):
        self.assertEqual(self.write("rjvgm.nth nj;t [jhjij"), "компьютер тоже хорошо")

    def test_punctuation(self):
        self.assertEqual(self.write("Ghbdtn? vbh/ hello, world."), "Привет, мир. hello, world.")
        self.assertEqual(self.write("ghbdtn, lheu."), "привет, друг.")
        self.assertEqual(self.write("ltkf. vbh/"), "делаю мир.")

    def test_explicit(self):
        self.type("ghbdtn")
        self.w.restore()
        self.assertEqual(self.w.finish(), "ghbdtn")
        self.type("abc")
        self.w.toggle()
        self.assertEqual(self.w.finish(), "фис")
        self.assertEqual(self.w.language, RU)

    def test_edit(self):
        self.type("ghbdf")
        self.w.erase()
        self.assertEqual(self.type("tn"), "привет")

    def test_unknown(self):
        self.assertEqual(self.write("qzxqxxz"), "qzxqxxz")

    def test_mapping(self):
        keys = "Привет, ёж. Юля любит чай! №"
        self.assertEqual(keys.translate(TO_EN).translate(TO_RU), keys)

    def test_one_letter(self):
        self.assertEqual(self.write("I a b z"), "I a b z")
